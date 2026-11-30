from io import BytesIO
import logging
import threading
import time

from gtts import gTTS

from services.llm_coach import (
    CoachError,
    LLMCoach,
    get_groq_client,
    resolve_groq_api_key,
)

logger = logging.getLogger(__name__)


def _as_number(metrics: dict, key: str) -> float | None:
    value = metrics.get(key)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


class TextToSpeech:
    """Converts short coaching text into MP3 audio bytes using gTTS."""

    def speak(self, text: str, lang: str = "en") -> bytes | None:
        cleaned = (text or "").strip()
        if not cleaned:
            return None

        buffer = BytesIO()
        gTTS(text=cleaned, lang=lang).write_to_fp(buffer)
        buffer.seek(0)
        return buffer.read()


class VoicePipeline:
    """Evaluates live exercise metrics and delivers rate-limited voice coaching cues."""

    MAJOR_EVENTS = frozenset(
        {"workout_started", "set_completed", "workout_completed"}
    )

    _MAJOR_EVENT_FALLBACKS = {
        "workout_started": "Session started! Stay focused and keep clean form.",
        "set_completed": "Great set! Take a quick breath and prepare for the next one.",
        "workout_completed": "Workout complete! Awesome effort today.",
        "no_pose_detected": "Step back so your full body is visible in the camera frame.",
    }

    def __init__(
        self,
        llm=None,
        tts=None,
        voice_enabled: bool | None = None,
        cooldown_seconds: float = 5.0,
        issue_repeat_cooldown_seconds: float = 8.0,
    ):
        self.llm = llm
        self.tts = tts
        self.voice_enabled = (tts is not None) if voice_enabled is None else bool(voice_enabled)
        self.cooldown_seconds = float(cooldown_seconds)
        self.issue_repeat_cooldown_seconds = float(issue_repeat_cooldown_seconds)
        self.last_spoken_at = 0.0
        self._last_issue = None
        self._last_issue_at = 0.0
        self._last_warning = None
        self._lock = threading.Lock()

    def set_voice_enabled(self, enabled: bool) -> None:
        """Enable or mute TTS output without interrupting text coaching."""
        with self._lock:
            self.voice_enabled = bool(enabled)
            if self.voice_enabled and self.tts is None:
                self.tts = TextToSpeech()

    def reset(self) -> None:
        with self._lock:
            self.last_spoken_at = 0.0
            self._last_issue = None
            self._last_issue_at = 0.0
            self._last_warning = None
        if self.llm is not None and hasattr(self.llm, "reset"):
            self.llm.reset()

    def consume_warning(self) -> str | None:
        """Return and clear the latest API warning message, if any."""
        with self._lock:
            warning = self._last_warning
            self._last_warning = None
            return warning

    def _find_form_issue(self, exercise: str, metrics: dict | None) -> str | None:
        if not isinstance(metrics, dict) or not metrics:
            return None

        if metrics.get("issue"):
            return str(metrics["issue"])

        name = (exercise or "").strip()

        if name == "Squats":
            depth = metrics.get("depth_status", "")
            back_angle = _as_number(metrics, "back_angle")
            if depth == "No Body Detected":
                return None
            if depth == "Keep Chest Up!" or (
                back_angle is not None and 0 < back_angle < 45
            ):
                return "The user is leaning too far forward during the squat — keep the chest up."
            if depth == "Go Lower":
                return "The user's squat is not deep enough — knees are not bending sufficiently."

        elif name == "Push-ups":
            alignment = metrics.get("body_alignment", "")
            back_angle = _as_number(metrics, "back_angle")
            if alignment == "No Body Detected":
                return None
            if alignment == "Keep Body Straight!" or (
                back_angle is not None and 0 < back_angle < 155
            ):
                return "The user's body is not straight during the push-up."
            if alignment == "Go Lower":
                return "The user is not lowering deep enough during the push-up."

        elif name == "Lunges":
            hip_status = metrics.get("hip_status", "")
            torso_angle = _as_number(metrics, "torso_angle")
            if hip_status == "No Body Detected":
                return None
            if hip_status == "Keep Torso Upright!" or (
                torso_angle is not None and torso_angle > 30
            ):
                return "The user is leaning their torso too far forward during the lunge."
            if hip_status == "Lower Hips":
                return "The user's lunge is not deep enough — lower the hips further."

        elif name == "Biceps Curls (Dumbbell)":
            swing_status = metrics.get("swing_status", "")
            extension_status = metrics.get("extension_status", "")
            shoulder_angle = _as_number(metrics, "shoulder_angle")
            if "No Body Detected" in (swing_status, extension_status):
                return None
            if swing_status == "Keep Elbow Still!" or (
                shoulder_angle is not None and shoulder_angle > 35
            ):
                return "The user is swinging their elbow forward — keep the upper arm still at the side."
            if extension_status == "Curl Higher":
                return "The user is not curling high enough for full biceps contraction."

        elif name == "Shoulder Press":
            extension_status = metrics.get("extension_status", "")
            back_arch_status = metrics.get("back_arch_status", "")
            back_angle = _as_number(metrics, "back_angle")
            if "No Body Detected" in (extension_status, back_arch_status):
                return None
            if back_arch_status == "Avoid Back Arch!" or (
                back_angle is not None and 0 < back_angle < 160
            ):
                return "The user is arching their lower back during the shoulder press — brace the core."
            if extension_status in ("Press Higher", "Press Overhead"):
                return "The user needs to press the weight all the way overhead to full lockout."

        return None

    def _prepare_event(
        self, event: str, exercise: str, metrics: dict | None
    ) -> tuple[str, str | None, float] | None:
        normalized_event = (event or "").strip()
        is_major_event = normalized_event in self.MAJOR_EVENTS
        is_no_pose = normalized_event == "no_pose_detected"
        issue = self._find_form_issue(exercise, metrics)

        if not is_major_event and not is_no_pose and not issue:
            return None

        cooldown_key = "__no_pose_detected__" if is_no_pose and not issue else issue
        now = time.monotonic()
        if not is_major_event:
            with self._lock:
                if (
                    self.last_spoken_at > 0.0
                    and (now - self.last_spoken_at) < self.cooldown_seconds
                ):
                    return None
                if (
                    cooldown_key == self._last_issue
                    and self._last_issue_at > 0.0
                    and (now - self._last_issue_at) < self.issue_repeat_cooldown_seconds
                ):
                    return None

        return normalized_event, issue, now

    def should_trigger(
        self, event: str, exercise: str, metrics: dict | None = None
    ) -> bool:
        return self._prepare_event(event, exercise, metrics) is not None

    def _generate_feedback_text(
        self, event: str, exercise: str, issue: str | None
    ) -> str:
        if self.llm is not None:
            try:
                text = self.llm.give_feedback(event, issue)
                if text:
                    return text.strip()
            except CoachError as exc:
                logger.warning("LLMCoach feedback failed, using fallback: %s", exc)
                with self._lock:
                    self._last_warning = str(exc)
            except Exception as exc:
                logger.warning("LLMCoach feedback failed, using fallback: %s", exc)
                with self._lock:
                    self._last_warning = (
                        "AI Coach encountered an error. Using static coaching messages."
                    )

        if issue:
            return issue
        return self._MAJOR_EVENT_FALLBACKS.get(
            event, f"Keep going on your {exercise or 'workout'}!"
        )

    def _synthesize_voice(self, text: str) -> bytes | None:
        with self._lock:
            enabled = self.voice_enabled
            tts = self.tts
        if not enabled or tts is None or not text:
            return None
        try:
            return tts.speak(text)
        except Exception as exc:
            logger.warning("TTS synthesis failed: %s", exc)
            return None

    def process_event(
        self, event: str, exercise: str, metrics: dict | None = None
    ) -> tuple[bytes | None, str] | None:
        prepared = self._prepare_event(event, exercise, metrics)
        if prepared is None:
            return None
        normalized_event, issue, now = prepared

        text = self._generate_feedback_text(normalized_event, exercise, issue)
        if not text:
            return None

        voice = self._synthesize_voice(text)

        with self._lock:
            self.last_spoken_at = now
            track_key = "__no_pose_detected__" if normalized_event == "no_pose_detected" and not issue else issue
            if track_key:
                self._last_issue = track_key
                self._last_issue_at = now

        return voice, text


def build_voice_pipeline(
    enable_voice: bool = True, api_key: str | None = None, secrets=None
) -> tuple[VoicePipeline, str | None]:
    """Create a VoicePipeline and return (pipeline, optional_warning_message)."""
    resolved_key = (
        api_key.strip() if isinstance(api_key, str) else resolve_groq_api_key(secrets)
    )

    llm = None
    warning = None
    if resolved_key:
        try:
            llm = LLMCoach(get_groq_client(resolved_key))
        except Exception as exc:
            logger.warning("Failed to initialize Groq client: %s", exc)
            warning = "Could not initialize Groq client. Using static coaching messages."
    else:
        warning = (
            "GROQ_API_KEY is missing. Using static coaching messages instead of AI feedback."
        )

    tts = TextToSpeech() if enable_voice else None
    return VoicePipeline(llm=llm, tts=tts, voice_enabled=enable_voice), warning
