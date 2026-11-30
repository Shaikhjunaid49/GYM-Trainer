import streamlit as st


def initial_session_defaults() -> None:
    """Initialize required Streamlit session_state defaults once."""
    defaults = {
        "reps": 0,
        "good_reps": 0,
        "bad_reps": 0,
        "sets_completed": 0,
        "current_set_reps": 0,
        "workout_complete": False,
        "last_notified_sets_completed": 0,
        "last_notified_workout_complete": False,
        "pending_start_cue": False,
        "last_coach_text": "",
        "coach_audio_cue_id": 0,
        "workout_started": False,
        "selected_exercise": "Squats",
        "selected_sets": 3,
        "selected_reps": 10,
        "voice_enabled": True,
        "camera_index": 0,
        "mirror_camera": True,
        "confirm_clear_history": False,
        "shown_coach_warnings": set(),
        "knee_angle": 0,
        "back_angle": 0,
        "elbow_angle": 0,
        "shoulder_angle": 0,
        "front_knee_angle": 0,
        "torso_angle": 0,
        "depth_status": "N/A",
        "body_alignment": "N/A",
        "hip_status": "N/A",
        "swing_status": "N/A",
        "extension_status": "N/A",
        "back_arch_status": "N/A",
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
