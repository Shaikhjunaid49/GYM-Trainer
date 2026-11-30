from pathlib import Path
import threading
import time

import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from detectors import (
    BicepsDetector,
    LungesDetector,
    PushupDetector,
    ShoulderPressDetector,
    SquatDetector,
)

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[1] / "ml_models" / "pose_landmarker_full.task"
)

POSE_CONNECTIONS = (
    (0, 1), (0, 4), (1, 2), (2, 3), (3, 7), (4, 5), (5, 6), (6, 8), (9, 10),
    (11, 12), (11, 13), (11, 23), (12, 14), (12, 24), (13, 15), (14, 16),
    (15, 17), (15, 19), (15, 21), (16, 18), (16, 20), (16, 22), (17, 19),
    (18, 20), (23, 24), (23, 25), (24, 26), (25, 27), (26, 28), (27, 29),
    (27, 31), (28, 30), (28, 32), (29, 31), (30, 32),
)

DETECTOR_MAP = {
    "Squats": SquatDetector,
    "Push-ups": PushupDetector,
    "Biceps Curls (Dumbbell)": BicepsDetector,
    "Shoulder Press": ShoulderPressDetector,
    "Lunges": LungesDetector,
}


class ExerciseVideoProcessor:
    """OpenCV video processor combining MediaPipe PoseLandmarker with exercise detectors."""

    def __init__(
        self,
        exercise: str = "Squats",
        target_sets: int = 3,
        reps_per_set: int = 10,
        model_path: str | Path | None = None,
        mirror: bool = True,
        initial_reps: int = 0,
        initial_good_reps: int = 0,
        initial_bad_reps: int = 0,
    ):
        self._lock = threading.Lock()
        self.mirror = mirror
        self._last_timestamp_ms = 0

        resolved_model_path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        if not resolved_model_path.exists():
            raise FileNotFoundError(
                f"Pose landmarker model not found at: {resolved_model_path}"
            )

        base_options = python.BaseOptions(model_asset_path=str(resolved_model_path))
        options = vision.PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.landmarker = vision.PoseLandmarker.create_from_options(options)

        self.exercise = exercise if exercise in DETECTOR_MAP else "Squats"
        self.target_sets = max(0, int(target_sets))
        self.reps_per_set = max(0, int(reps_per_set))
        self.detector = DETECTOR_MAP[self.exercise]()
        self.detector.restore_counts(
            reps=initial_reps,
            good_reps=initial_good_reps,
            bad_reps=initial_bad_reps,
        )
        self._latest_metrics = self._build_metrics(
            {
                "reps": self.detector.reps,
                "good_reps": self.detector.good_reps,
                "bad_reps": self.detector.bad_reps,
                "stage": None,
            }
        )

    def _build_metrics(self, detector_result: dict) -> dict:
        total_reps = int(detector_result.get("reps", 0))
        if self.reps_per_set > 0:
            raw_sets = total_reps // self.reps_per_set
            sets_completed = (
                min(self.target_sets, raw_sets) if self.target_sets > 0 else raw_sets
            )
            workout_complete = (
                self.target_sets > 0 and sets_completed >= self.target_sets
            )
            current_set_reps = (
                self.reps_per_set if workout_complete else (total_reps % self.reps_per_set)
            )
        else:
            sets_completed = 0
            current_set_reps = total_reps
            workout_complete = False

        return {
            "exercise": self.exercise,
            "good_reps": int(detector_result.get("good_reps", 0)),
            "bad_reps": int(detector_result.get("bad_reps", 0)),
            **detector_result,
            "current_set_reps": current_set_reps,
            "sets_completed": sets_completed,
            "workout_complete": workout_complete,
        }

    def get_metrics(self) -> dict:
        with self._lock:
            return dict(self._latest_metrics)

    def _next_timestamp_ms(self) -> int:
        now_ms = int(time.monotonic() * 1000)
        if now_ms <= self._last_timestamp_ms:
            now_ms = self._last_timestamp_ms + 1
        self._last_timestamp_ms = now_ms
        return now_ms

    @staticmethod
    def _is_form_alert(status_text: str) -> bool:
        return status_text in {
            "Keep Chest Up!",
            "Keep Body Straight!",
            "Keep Torso Upright!",
            "Keep Elbow Still!",
            "Avoid Back Arch!",
        }

    @staticmethod
    def _draw_pose_landmarks(image_bgr, pose_landmarks, form_alert: bool = False) -> None:
        h, w = image_bgr.shape[:2]
        line_color = (75, 95, 255) if form_alert else (145, 225, 95)
        dot_color = (90, 110, 255) if form_alert else (140, 235, 16)
        points = [
            (int(lm.x * w), int(lm.y * h), getattr(lm, "visibility", 1.0) or 0.0)
            for lm in pose_landmarks
        ]
        for start_idx, end_idx in POSE_CONNECTIONS:
            if start_idx < len(points) and end_idx < len(points):
                x1, y1, v1 = points[start_idx]
                x2, y2, v2 = points[end_idx]
                if v1 >= 0.5 and v2 >= 0.5:
                    cv2.line(image_bgr, (x1, y1), (x2, y2), line_color, 2, cv2.LINE_AA)
        for x, y, vis in points:
            if vis >= 0.5:
                cv2.circle(image_bgr, (x, y), 5, (15, 20, 28), -1, cv2.LINE_AA)
                cv2.circle(image_bgr, (x, y), 3, dot_color, -1, cv2.LINE_AA)

    @staticmethod
    def _extract_status_text(metrics: dict) -> str:
        for key in (
            "depth_status",
            "body_alignment",
            "hip_status",
            "extension_status",
            "swing_status",
            "back_arch_status",
        ):
            val = metrics.get(key)
            if val:
                return str(val)
        return "Ready"

    @staticmethod
    def _extract_primary_angle(metrics: dict) -> tuple[str, int] | None:
        for key, label in (
            ("knee_angle", "KNEE"),
            ("front_knee_angle", "KNEE"),
            ("elbow_angle", "ELBOW"),
            ("back_angle", "BACK"),
        ):
            if key in metrics:
                return label, int(metrics[key])
        return None

    def _draw_overlay(self, image_bgr, metrics: dict) -> None:
        h, w = image_bgr.shape[:2]
        status_text = self._extract_status_text(metrics)
        is_alert = self._is_form_alert(status_text)
        no_body = not metrics.get("pose_detected", True) or status_text == "No Body Detected"

        if is_alert:
            accent_color = (75, 95, 255)
        elif no_body:
            accent_color = (70, 190, 250)
        else:
            accent_color = (129, 185, 16)  # BGR for emerald #10B981

        panel_x1, panel_y1 = 14, 14
        panel_x2 = min(335, max(220, w - 14))
        panel_y2 = min(104, h - 14)
        if panel_x2 <= panel_x1 or panel_y2 <= panel_y1:
            return

        overlay = image_bgr.copy()
        cv2.rectangle(overlay, (panel_x1, panel_y1), (panel_x2, panel_y2), (14, 19, 28), -1)
        cv2.addWeighted(overlay, 0.68, image_bgr, 0.32, 0, image_bgr)
        cv2.rectangle(image_bgr, (panel_x1, panel_y1), (panel_x1 + 4, panel_y2), accent_color, -1)

        reps = metrics.get("reps", 0)
        good_reps = metrics.get("good_reps", 0)
        bad_reps = metrics.get("bad_reps", 0)
        stage = str(metrics.get("stage") or "-").upper()
        exercise_name = metrics.get("exercise", self.exercise)

        cv2.putText(
            image_bgr,
            f"{exercise_name} | {stage}",
            (panel_x1 + 14, panel_y1 + 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            accent_color,
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            image_bgr,
            f"REPS: {reps}   OK: {good_reps}  ERR: {bad_reps}",
            (panel_x1 + 14, panel_y1 + 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.54,
            (248, 250, 252),
            2,
            cv2.LINE_AA,
        )

        angle_info = self._extract_primary_angle(metrics)
        angle_prefix = f"{angle_info[0]} {angle_info[1]}d | " if angle_info else ""
        display_status = "Step into frame" if no_body else status_text
        cv2.putText(
            image_bgr,
            f"{angle_prefix}{display_status}",
            (panel_x1 + 14, panel_y1 + 76),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (203, 213, 225),
            1,
            cv2.LINE_AA,
        )

    def process_frame(self, image_bgr, flip: bool | None = None):
        """Process a BGR OpenCV frame: detect pose, update metrics, and draw overlay."""
        should_flip = self.mirror if flip is None else flip
        frame_bgr = cv2.flip(image_bgr, 1) if should_flip else image_bgr.copy()

        image_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image_rgb)
        detection_result = self.landmarker.detect_for_video(
            mp_image, self._next_timestamp_ms()
        )

        pose_landmarks = (
            detection_result.pose_landmarks[0]
            if detection_result.pose_landmarks
            else None
        )

        with self._lock:
            detector_result = self.detector.process(pose_landmarks)
            detector_result["pose_detected"] = pose_landmarks is not None
            metrics = self._build_metrics(detector_result)
            self._latest_metrics = metrics

        if pose_landmarks is not None:
            status_text = self._extract_status_text(metrics)
            self._draw_pose_landmarks(
                frame_bgr,
                pose_landmarks,
                form_alert=self._is_form_alert(status_text),
            )

        self._draw_overlay(frame_bgr, metrics)
        return frame_bgr

    def close(self) -> None:
        if getattr(self, "landmarker", None) is not None:
            self.landmarker.close()
            self.landmarker = None
