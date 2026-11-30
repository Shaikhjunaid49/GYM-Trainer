from concurrent.futures import ThreadPoolExecutor
import html
import sys
import time

import streamlit as st

try:
    import cv2
    from dotenv import load_dotenv

    from services.auth import render_login_wall
    from services.config import EXERCISE_GUIDES, EXERCISE_METRICS, EXERCISE_OPTIONS
    from services.exercise_repository import (
        get_or_create_user,
        get_user_overview,
        init_db,
        save_workout_session,
    )
    from services.exercise_video_processor import ExerciseVideoProcessor
    from services.history_page import render_history_page
    from services.session_state import initial_session_defaults
    from services.voice_pipeline import build_voice_pipeline
except ModuleNotFoundError as exc:
    st.error(
        f"Missing dependency `{exc.name}` in `{sys.executable}`.\n\n"
        "Install dependencies with `pip install -r requirements.txt` or run with `.venv`:\n\n"
        "```powershell\n"
        ".\\.venv\\Scripts\\python.exe -m streamlit run main.py\n"
        "```"
    )
    st.stop()


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.15rem !important;
            padding-bottom: 1rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            max-width: 1480px;
        }
        header[data-testid="stHeader"] {
            background: transparent;
        }
        [data-testid="stSidebar"] {
            border-right: 1px solid rgba(255, 255, 255, 0.06);
        }
        [data-testid="stMetric"] {
            background: rgba(20, 26, 36, 0.88);
            border: 1px solid rgba(255, 255, 255, 0.07);
            border-radius: 12px;
            padding: 12px 14px;
        }
        [data-testid="stMetricLabel"] {
            color: #94A3B8 !important;
            font-size: 0.78rem !important;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.35rem !important;
            font-weight: 700 !important;
            color: #F8FAFC !important;
        }
        [data-testid="stImage"] {
            display: flex;
            justify-content: center;
            align-items: center;
            background: #060910;
            border: 1px solid rgba(16, 185, 129, 0.3);
            border-radius: 16px;
            padding: 6px;
            box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
            overflow: hidden;
        }
        [data-testid="stImage"] img {
            max-height: calc(100vh - 165px) !important;
            width: 100% !important;
            height: auto !important;
            object-fit: contain !important;
            border-radius: 11px !important;
        }
        .studio-card {
            background: linear-gradient(155deg, rgba(20, 26, 36, 0.95), rgba(14, 19, 28, 0.95));
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 16px;
            padding: 20px 22px;
            margin-bottom: 14px;
        }
        .studio-card-accent {
            border: 1px solid rgba(16, 185, 129, 0.28);
        }
        .live-topbar {
            display: flex;
            align-items: center;
            gap: 12px;
            flex-wrap: wrap;
            padding: 4px 0;
        }
        .live-pill {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 5px 13px;
            border-radius: 999px;
            background: rgba(16, 185, 129, 0.14);
            border: 1px solid rgba(16, 185, 129, 0.4);
            color: #34D399;
            font-weight: 700;
            font-size: 0.84rem;
            letter-spacing: 0.04em;
        }
        .live-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #10B981;
            display: inline-block;
        }
        .coach-card {
            background: linear-gradient(145deg, rgba(16, 185, 129, 0.12), rgba(20, 26, 36, 0.95));
            border: 1px solid rgba(16, 185, 129, 0.32);
            border-radius: 14px;
            padding: 14px 16px;
            margin-bottom: 8px;
        }
        .coach-card-title {
            font-size: 0.74rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #34D399;
            margin-bottom: 6px;
        }
        .coach-card-text {
            font-size: 0.98rem;
            line-height: 1.45;
            color: #F8FAFC;
            margin: 0;
        }
        .section-caption {
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            margin: 10px 0 6px 0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _show_warning_once(message: str | None, slot=None) -> None:
    """Display a coach warning once without repeating it on every rerun."""
    if not message:
        return
    shown = st.session_state.setdefault("shown_coach_warnings", set())
    if message in shown:
        return
    shown.add(message)
    target = slot if slot is not None else st
    target.warning(message)


def _logout_user() -> None:
    for key in ("user_id", "username", "last_session_notice", "camera_error"):
        st.session_state.pop(key, None)
    st.session_state["workout_started"] = False
    st.session_state["nav_page"] = "🏋️ Live Workout"
    st.rerun()


def _start_workout_session() -> None:
    st.session_state["workout_started"] = True
    st.session_state["reps"] = 0
    st.session_state["good_reps"] = 0
    st.session_state["bad_reps"] = 0
    st.session_state["current_set_reps"] = 0
    st.session_state["sets_completed"] = 0
    st.session_state["workout_complete"] = False
    st.session_state["last_notified_sets_completed"] = 0
    st.session_state["last_notified_workout_complete"] = False
    st.session_state["pending_start_cue"] = True
    st.session_state["last_coach_text"] = ""
    st.session_state["pending_nav_page"] = "🏋️ Live Workout"
    st.session_state.pop("last_session_notice", None)
    st.session_state.pop("camera_error", None)
    st.rerun()


def _finish_workout_session(camera_error: str | None = None) -> None:
    """Persist completed reps, stop the active workout, and rerun."""
    notice = save_workout_session(
        username=st.session_state.get("username"),
        exercise=st.session_state.get("selected_exercise"),
        total_reps=st.session_state.get("reps", 0),
        sets_completed=st.session_state.get("sets_completed", 0),
        good_reps=st.session_state.get("good_reps", 0),
        bad_reps=st.session_state.get("bad_reps", 0),
    )
    if notice:
        st.session_state["last_session_notice"] = notice
    if camera_error:
        st.session_state["camera_error"] = camera_error
    st.session_state["workout_started"] = False
    st.rerun()


def _render_coach_banner(feedback_slot, coach_text: str) -> None:
    safe_text = html.escape(coach_text)
    feedback_slot.markdown(
        f"""
        <div class="coach-card">
            <div class="coach-card-title">🗣️ AI Coach</div>
            <p class="coach-card-text">{safe_text}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _update_progress_hud(hud_slots: dict) -> None:
    reps = int(st.session_state.get("reps", 0))
    good_reps = int(st.session_state.get("good_reps", 0))
    bad_reps = int(st.session_state.get("bad_reps", 0))
    current_set_reps = int(st.session_state.get("current_set_reps", 0))
    sets_completed = int(st.session_state.get("sets_completed", 0))
    target_sets = max(1, int(st.session_state.get("selected_sets", 3)))
    target_reps = max(1, int(st.session_state.get("selected_reps", 10)))

    accuracy = round((good_reps / reps) * 100.0, 1) if reps > 0 else 0.0
    total_target = target_sets * target_reps
    progress_ratio = min(1.0, reps / total_target) if total_target > 0 else 0.0

    hud_slots["progress_bar"].progress(
        progress_ratio,
        text=f"Workout Progress: {reps} / {total_target} target reps",
    )
    hud_slots["total_reps"].metric("Total Reps", f"{reps}")
    hud_slots["accuracy"].metric(
        "Form Accuracy",
        f"{accuracy}%",
        delta=f"{good_reps} ✅  {bad_reps} ❌" if reps > 0 else "Ready",
        delta_color="off",
    )
    hud_slots["current_set"].metric(
        "Current Set",
        f"{current_set_reps} / {target_reps}",
    )
    hud_slots["sets_completed"].metric(
        "Sets Completed",
        f"{sets_completed} / {target_sets}",
    )


def _update_exercise_metrics(exercise: str, metric_slots: list) -> None:
    config = EXERCISE_METRICS.get(exercise, [])
    for slot, (label, key, suffix) in zip(metric_slots, config):
        default = 0 if suffix else "-"
        value = st.session_state.get(key, default)
        slot.metric(label, f"{value}{suffix}")


def _render_sidebar(workout_started: bool) -> None:
    with st.sidebar:
        st.markdown("## 🏋️ Apna AI Coach")
        username = st.session_state.get("username")
        if username:
            user_col, logout_col = st.columns([2, 1], vertical_alignment="center")
            user_col.caption(f"👤 **{username}**")
            if not workout_started and logout_col.button(
                "Switch",
                width="stretch",
                key="sidebar_switch_user_btn",
            ):
                _logout_user()

        st.radio(
            "Navigation",
            options=["🏋️ Live Workout", "📊 Workout History"],
            key="nav_page",
            disabled=workout_started,
        )
        st.divider()
        st.subheader("Workout Plan")

        if not workout_started:
            current_exercise = st.session_state.get("selected_exercise", "Squats")
            exercise_index = (
                EXERCISE_OPTIONS.index(current_exercise)
                if current_exercise in EXERCISE_OPTIONS
                else 0
            )
            st.session_state["selected_exercise"] = st.selectbox(
                "Exercise", options=EXERCISE_OPTIONS, index=exercise_index
            )
            sets_col, reps_col = st.columns(2)
            with sets_col:
                st.session_state["selected_sets"] = st.number_input(
                    "Sets",
                    min_value=1,
                    max_value=50,
                    value=int(st.session_state.get("selected_sets", 3)),
                    step=1,
                )
            with reps_col:
                st.session_state["selected_reps"] = st.number_input(
                    "Reps / Set",
                    min_value=1,
                    max_value=50,
                    value=int(st.session_state.get("selected_reps", 10)),
                    step=1,
                )
            st.session_state["voice_enabled"] = st.toggle(
                "🔊 AI Voice Coach",
                value=bool(st.session_state.get("voice_enabled", True)),
            )

            with st.expander("📷 Camera Settings", expanded=False):
                st.session_state["camera_index"] = st.selectbox(
                    "Camera Device",
                    options=[0, 1, 2],
                    index=[0, 1, 2].index(
                        int(st.session_state.get("camera_index", 0))
                        if int(st.session_state.get("camera_index", 0)) in (0, 1, 2)
                        else 0
                    ),
                    format_func=lambda idx: f"Camera {idx}" + (" (Default)" if idx == 0 else ""),
                )
                st.session_state["mirror_camera"] = st.toggle(
                    "Mirror Webcam",
                    value=bool(st.session_state.get("mirror_camera", True)),
                )

            st.markdown("")
            if st.button(
                "▶ Start Session",
                type="primary",
                width="stretch",
                key="start_session_btn",
            ):
                _start_workout_session()
            return

        exercise = st.session_state.get("selected_exercise")
        sets = st.session_state.get("selected_sets")
        reps = st.session_state.get("selected_reps")
        st.success(f"🟢 Active: **{exercise}**\n\n{sets} Sets × {reps} Reps")

        st.session_state["voice_enabled"] = st.toggle(
            "🔊 AI Voice Audio",
            value=bool(st.session_state.get("voice_enabled", True)),
            key="active_voice_toggle",
        )
        st.caption(
            "Unmuted: voice + text cues"
            if st.session_state["voice_enabled"]
            else "Muted: text cues only"
        )

        if st.button("⏹ End Session", width="stretch", key="end_session_button"):
            _finish_workout_session()

        guide = EXERCISE_GUIDES.get(exercise)
        if guide:
            st.divider()
            st.caption(f"**Camera Tip:** {guide['camera_tip']}")


def _render_idle_page() -> None:
    selected_exercise = st.session_state.get("selected_exercise", "Squats")
    selected_sets = int(st.session_state.get("selected_sets", 3))
    selected_reps = int(st.session_state.get("selected_reps", 10))
    voice_on = bool(st.session_state.get("voice_enabled", True))
    guide = EXERCISE_GUIDES.get(selected_exercise, {})

    st.markdown("## 🏋️ Training Studio")
    st.caption(
        "Configure your workout in the sidebar, position your camera so your full form is visible, and start your live AI-guided session."
    )

    user_id = st.session_state.get("user_id")
    if user_id is not None:
        overview = get_user_overview(user_id)
        if overview["sessions"] > 0:
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Lifetime Sessions", f"{overview['sessions']}")
            k2.metric("Total Reps Logged", f"{overview['total_reps']}")
            k3.metric("Clean Reps", f"{overview['good_reps']}")
            k4.metric("Overall Accuracy", f"{overview['accuracy']}%")

    plan_col, launch_col = st.columns([1.45, 1.0], gap="large")

    with plan_col:
        checkpoints_html = "".join(
            f"<li style='margin-bottom:6px; color:#CBD5E1;'>{html.escape(cp)}</li>"
            for cp in guide.get("checkpoints", [])
        )
        muscles = html.escape(guide.get("muscles", "Full Body"))
        camera_tip = html.escape(
            guide.get("camera_tip", "Ensure your full body is visible in frame.")
        )
        st.markdown(
            f"""
            <div class="studio-card studio-card-accent">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
                    <span style="color:#34D399; font-weight:700; font-size:0.78rem; letter-spacing:0.06em; text-transform:uppercase;">
                        Selected Exercise
                    </span>
                    <span style="background:rgba(16,185,129,0.14); color:#34D399; padding:3px 10px; border-radius:999px; font-size:0.8rem; font-weight:600;">
                        {selected_sets} Sets × {selected_reps} Reps ({selected_sets * selected_reps} Total)
                    </span>
                </div>
                <h2 style="margin:0 0 6px 0; color:#F8FAFC;">{html.escape(selected_exercise)}</h2>
                <p style="margin:0 0 14px 0; color:#94A3B8; font-size:0.92rem;">
                    <strong style="color:#E2E8F0;">Target Muscles:</strong> {muscles}
                </p>
                <div style="margin-bottom:14px;">
                    <div style="font-size:0.8rem; font-weight:700; color:#E2E8F0; text-transform:uppercase; letter-spacing:0.04em; margin-bottom:6px;">
                        AI Form Checkpoints
                    </div>
                    <ul style="margin:0; padding-left:18px; font-size:0.92rem;">
                        {checkpoints_html}
                    </ul>
                </div>
                <div style="background:rgba(56,189,248,0.08); border:1px solid rgba(56,189,248,0.25); border-radius:10px; padding:10px 12px; color:#BAE6FD; font-size:0.88rem;">
                    📷 <strong>Camera Setup:</strong> {camera_tip}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with launch_col:
        voice_label = "Active (Voice + Text)" if voice_on else "Muted (Text Only)"
        cam_idx = int(st.session_state.get("camera_index", 0))
        mirror_label = "Mirrored" if st.session_state.get("mirror_camera", True) else "Standard"
        st.markdown(
            f"""
            <div class="studio-card">
                <div style="color:#94A3B8; font-weight:700; font-size:0.78rem; letter-spacing:0.06em; text-transform:uppercase; margin-bottom:10px;">
                    Session Readiness
                </div>
                <div style="display:flex; flex-direction:column; gap:10px; font-size:0.92rem; color:#E2E8F0; margin-bottom:8px;">
                    <div>🎯 <strong>Goal:</strong> {selected_sets * selected_reps} reps across {selected_sets} sets</div>
                    <div>🗣️ <strong>AI Coach:</strong> {voice_label}</div>
                    <div>📷 <strong>Camera:</strong> Device {cam_idx} ({mirror_label})</div>
                    <div>📐 <strong>Viewport Fit:</strong> Auto-scaled live stage + side HUD</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button(
            "▶ Start Live Workout",
            type="primary",
            width="stretch",
            key="main_start_session_btn",
        ):
            _start_workout_session()
        if st.button(
            "📊 View Workout History",
            type="secondary",
            width="stretch",
            key="main_view_history_btn",
        ):
            st.session_state["pending_nav_page"] = "📊 Workout History"
            st.rerun()


def _next_coach_event(metrics: dict, no_pose_seconds: float = 0.0) -> str:
    if metrics.get("workout_complete") and not st.session_state.get(
        "last_notified_workout_complete", False
    ):
        st.session_state["last_notified_workout_complete"] = True
        return "workout_completed"
    if metrics.get("sets_completed", 0) > st.session_state.get(
        "last_notified_sets_completed", 0
    ):
        st.session_state["last_notified_sets_completed"] = metrics["sets_completed"]
        return "set_completed"
    if not metrics.get("pose_detected", True) and no_pose_seconds >= 2.5:
        return "no_pose_detected"
    return "ongoing_form_check"


def _get_voice_pipeline(reset_cooldowns: bool = False):
    enable_voice = bool(st.session_state.get("voice_enabled", True))
    voice_pipeline = st.session_state.get("voice_pipeline")
    if voice_pipeline is None:
        voice_pipeline, warning = build_voice_pipeline(
            enable_voice=enable_voice,
            secrets=getattr(st, "secrets", None),
        )
        st.session_state["voice_pipeline"] = voice_pipeline
        _show_warning_once(warning)
    else:
        if reset_cooldowns:
            voice_pipeline.reset()
        voice_pipeline.set_voice_enabled(enable_voice)
    return voice_pipeline


def _make_unique_mp3_bytes(voice_bytes: bytes, cue_id: int) -> bytes:
    """Attach a unique ID3v1 tag so repeated MP3 cues get distinct Streamlit media URLs."""
    payload = bytes(voice_bytes)
    comment = f"cue-{cue_id}".encode("ascii")[:30].ljust(30, b"\x00")
    tag = (
        b"TAG"
        + b"\x00" * 30
        + b"\x00" * 30
        + b"\x00" * 30
        + b"\x00" * 4
        + comment
        + b"\xff"
    )
    if len(payload) >= 128 and payload[-128:-125] == b"TAG":
        return payload[:-128] + tag
    return payload + tag


def _render_coach_result(
    coach_result, feedback_slot, audio_slot, warning_slot, voice_pipeline
) -> None:
    _show_warning_once(voice_pipeline.consume_warning(), slot=warning_slot)
    if not coach_result:
        return
    voice_bytes, coach_text = coach_result
    st.session_state["last_coach_text"] = coach_text
    _render_coach_banner(feedback_slot, coach_text)
    if voice_bytes and st.session_state.get("voice_enabled", True):
        cue_id = int(st.session_state.get("coach_audio_cue_id", 0)) + 1
        st.session_state["coach_audio_cue_id"] = cue_id
        unique_audio = _make_unique_mp3_bytes(voice_bytes, cue_id)
        audio_slot.audio(unique_audio, format="audio/mp3", autoplay=True)
    else:
        audio_slot.empty()


def _run_workout_session() -> None:
    exercise = st.session_state.get("selected_exercise", "Squats")
    target_sets = int(st.session_state.get("selected_sets", 3))
    target_reps = int(st.session_state.get("selected_reps", 10))
    camera_index = int(st.session_state.get("camera_index", 0))
    mirror_camera = bool(st.session_state.get("mirror_camera", True))

    top_left, top_right = st.columns([4, 1], vertical_alignment="center")
    with top_left:
        st.markdown(
            f"""
            <div class="live-topbar">
                <span class="live-pill"><span class="live-dot"></span> LIVE SESSION</span>
                <span style="font-size:1.25rem; font-weight:700; color:#F8FAFC;">{html.escape(exercise)}</span>
                <span style="color:#94A3B8; font-size:0.92rem;">Plan: {target_sets} Sets × {target_reps} Reps</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with top_right:
        if st.button(
            "⏹ End Session",
            type="primary",
            width="stretch",
            key="main_end_session_btn",
        ):
            _finish_workout_session()

    stage_col, hud_col = st.columns([1.65, 1.0], gap="large")

    with stage_col:
        frame_placeholder = st.empty()
        warning_slot = st.empty()

    with hud_col:
        complete_slot = st.empty()
        coach_feedback_slot = st.empty()
        coach_audio_slot = st.empty()

        st.markdown('<div class="section-caption">Session Progress</div>', unsafe_allow_html=True)
        progress_bar_slot = st.empty()
        r1_c1, r1_c2 = st.columns(2)
        r2_c1, r2_c2 = st.columns(2)
        hud_slots = {
            "progress_bar": progress_bar_slot,
            "total_reps": r1_c1.empty(),
            "accuracy": r1_c2.empty(),
            "current_set": r2_c1.empty(),
            "sets_completed": r2_c2.empty(),
        }
        _update_progress_hud(hud_slots)

        st.markdown('<div class="section-caption">Live Form Telemetry</div>', unsafe_allow_html=True)
        m_c1, m_c2, m_c3 = st.columns(3)
        metric_slots = [m_c1.empty(), m_c2.empty(), m_c3.empty()]
        _update_exercise_metrics(exercise, metric_slots)

    initial_coach_text = st.session_state.get("last_coach_text") or (
        f"Starting {exercise}. Step into frame and keep clean, controlled form."
    )
    _render_coach_banner(coach_feedback_slot, initial_coach_text)

    is_fresh_start = bool(st.session_state.get("pending_start_cue", False))
    voice_pipeline = _get_voice_pipeline(reset_cooldowns=is_fresh_start)

    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        cap.release()
        _finish_workout_session(
            camera_error=(
                f"Could not open webcam (Device {camera_index}). Check camera permissions, close other apps using the camera, or try another Camera Device in sidebar settings."
            )
        )
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    try:
        processor = ExerciseVideoProcessor(
            exercise=exercise,
            target_sets=target_sets,
            reps_per_set=target_reps,
            mirror=False,
            initial_reps=st.session_state.get("reps", 0),
            initial_good_reps=st.session_state.get("good_reps", 0),
            initial_bad_reps=st.session_state.get("bad_reps", 0),
        )
    except Exception as exc:
        cap.release()
        _finish_workout_session(camera_error=f"Failed to load pose model: {exc}")
        return

    coach_executor = ThreadPoolExecutor(max_workers=1)
    coach_future = None
    if is_fresh_start:
        st.session_state["pending_start_cue"] = False
        coach_future = coach_executor.submit(
            voice_pipeline.process_event,
            "workout_started",
            exercise,
            {},
        )

    camera_failed = False
    no_pose_since = None
    completion_banner_shown = bool(st.session_state.get("workout_complete", False))
    if completion_banner_shown:
        complete_slot.success("🎉 Target workout complete! Click **End Session** to save & view history.")

    try:
        while cap.isOpened() and st.session_state.get("workout_started", False):
            ret, frame = cap.read()
            if not ret:
                camera_failed = True
                break

            if mirror_camera:
                frame = cv2.flip(frame, 1)

            frame = processor.process_frame(frame, flip=False)
            metrics = processor.get_metrics()
            for key, value in metrics.items():
                if key != "exercise":
                    st.session_state[key] = value

            if metrics.get("pose_detected", True):
                no_pose_since = None
                no_pose_seconds = 0.0
            else:
                now_mono = time.monotonic()
                if no_pose_since is None:
                    no_pose_since = now_mono
                no_pose_seconds = now_mono - no_pose_since

            if metrics.get("workout_complete") and not completion_banner_shown:
                completion_banner_shown = True
                complete_slot.success(
                    "🎉 Target workout complete! Click **End Session** when ready to save."
                )

            if coach_future is not None and coach_future.done():
                try:
                    coach_result = coach_future.result()
                except Exception:
                    coach_result = None
                coach_future = None
                _render_coach_result(
                    coach_result,
                    coach_feedback_slot,
                    coach_audio_slot,
                    warning_slot,
                    voice_pipeline,
                )

            coach_event = _next_coach_event(metrics, no_pose_seconds=no_pose_seconds)
            if coach_future is None and voice_pipeline.should_trigger(
                coach_event, exercise, metrics
            ):
                coach_future = coach_executor.submit(
                    voice_pipeline.process_event,
                    coach_event,
                    exercise,
                    dict(metrics),
                )

            _update_progress_hud(hud_slots)
            _update_exercise_metrics(exercise, metric_slots)

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_placeholder.image(frame_rgb, channels="RGB", width="stretch")
    finally:
        coach_executor.shutdown(wait=False, cancel_futures=True)
        processor.close()
        cap.release()

    if camera_failed:
        _finish_workout_session(
            camera_error=(
                "Lost connection to the camera. Any completed reps have been saved."
            )
        )


def _route_page(workout_started: bool) -> None:
    if st.session_state.get("nav_page") == "📊 Workout History" and not workout_started:
        username = st.session_state.get("username")
        user_id = st.session_state.get("user_id")
        if user_id is None and username:
            user_id = get_or_create_user(username)["id"]
            st.session_state["user_id"] = user_id
        if user_id is not None:
            render_history_page(user_id)
        return

    if st.session_state.get("camera_error"):
        st.error(st.session_state.pop("camera_error"))

    if st.session_state.get("last_session_notice"):
        st.success(st.session_state["last_session_notice"])

    if not workout_started:
        _render_idle_page()
    else:
        _run_workout_session()


def main() -> None:
    load_dotenv()

    st.set_page_config(
        page_icon="🏋️",
        page_title="Apna AI Gym Coach",
        initial_sidebar_state="expanded",
        layout="wide",
    )
    _inject_styles()

    init_db()
    if not render_login_wall():
        return

    initial_session_defaults()

    if "voice_pipeline" not in st.session_state:
        with st.spinner("Connecting to AI Coach..."):
            pipeline, warning = build_voice_pipeline(
                enable_voice=st.session_state.get("voice_enabled", True),
                secrets=getattr(st, "secrets", None),
            )
        st.session_state["voice_pipeline"] = pipeline
        _show_warning_once(warning)

    workout_started = st.session_state.get("workout_started", False)

    if "pending_nav_page" in st.session_state:
        st.session_state["nav_page"] = st.session_state.pop("pending_nav_page")
    elif "nav_page" not in st.session_state:
        st.session_state["nav_page"] = "🏋️ Live Workout"

    _render_sidebar(workout_started)
    _route_page(workout_started)


if __name__ == "__main__":
    main()
