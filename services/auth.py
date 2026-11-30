import streamlit as st

from services.exercise_repository import get_or_create_user


def render_login_wall() -> bool:
    """Render the username login form and return True once a user is signed in."""
    if st.session_state.get("user_id") is not None:
        return True

    _, center_col, _ = st.columns([1, 1.3, 1])
    with center_col:
        st.markdown(
            """
            <div style="
                background: linear-gradient(145deg, rgba(20, 26, 36, 0.96), rgba(13, 18, 28, 0.96));
                border: 1px solid rgba(16, 185, 129, 0.28);
                border-radius: 18px;
                padding: 28px 28px 22px 28px;
                margin-top: 24px;
                margin-bottom: 18px;
                box-shadow: 0 20px 45px rgba(0, 0, 0, 0.4);
            ">
                <div style="
                    display: inline-block;
                    padding: 4px 12px;
                    border-radius: 999px;
                    background: rgba(16, 185, 129, 0.14);
                    border: 1px solid rgba(16, 185, 129, 0.35);
                    color: #34D399;
                    font-size: 0.78rem;
                    font-weight: 600;
                    letter-spacing: 0.04em;
                    margin-bottom: 12px;
                ">AI VISION + VOICE COACHING</div>
                <h1 style="margin: 0 0 8px 0; font-size: 2rem; color: #F8FAFC;">
                    🏋️ Apna AI Gym Coach
                </h1>
                <p style="margin: 0 0 18px 0; color: #94A3B8; font-size: 0.98rem; line-height: 1.5;">
                    Real-time pose tracking, automatic rep counting, live form corrections, and workout analytics in one workspace.
                </p>
                <div style="display: flex; gap: 10px; flex-wrap: wrap; color: #CBD5E1; font-size: 0.84rem;">
                    <span style="background: rgba(255,255,255,0.05); padding: 5px 10px; border-radius: 8px;">⚡ 5 Exercises</span>
                    <span style="background: rgba(255,255,255,0.05); padding: 5px 10px; border-radius: 8px;">🎯 Form Accuracy</span>
                    <span style="background: rgba(255,255,255,0.05); padding: 5px 10px; border-radius: 8px;">🗣️ Live Voice Cues</span>
                    <span style="background: rgba(255,255,255,0.05); padding: 5px 10px; border-radius: 8px;">📊 Session History</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.form("login_form", clear_on_submit=False):
            username = st.text_input(
                "Athlete Username",
                placeholder="Enter a unique name (e.g. junaid)",
            )
            submit_button = st.form_submit_button(
                "Enter Training Studio →",
                type="primary",
                width="stretch",
            )

            if submit_button:
                cleaned_name = username.strip()
                if not cleaned_name:
                    st.error("Please enter a username to continue.")
                    return False

                user = get_or_create_user(cleaned_name)
                st.session_state["username"] = user["name"]
                st.session_state["user_id"] = user["id"]
                st.rerun()

    return False
