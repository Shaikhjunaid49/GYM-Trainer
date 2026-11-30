import pandas as pd
import streamlit as st

from services.exercise_repository import (
    clear_user_exercises,
    get_user_exercise_summary,
    get_user_exercises,
)


def _calc_accuracy(good_reps: int, total_reps: int) -> float:
    if total_reps <= 0:
        return 0.0
    return round((good_reps / total_reps) * 100.0, 1)


def render_history_page(user_id: int) -> None:
    st.markdown("## 📊 Workout History & Form Analytics")

    if st.session_state.pop("history_cleared_notice", False):
        st.success("Workout history cleared.")

    rows = get_user_exercises(user_id)
    summary_rows = get_user_exercise_summary(user_id)

    if not rows:
        st.session_state["confirm_clear_history"] = False
        st.info(
            "No workout sessions saved yet. Start a workout in **Live Workout**, complete some reps, and click **End Session** to see your analytics here."
        )
        return

    total_sessions = sum(int(r["sessions"]) for r in summary_rows)
    total_reps = sum(int(r["total_reps"]) for r in summary_rows)
    total_good = sum(int(r["good_reps"]) for r in summary_rows)
    total_bad = sum(int(r["bad_reps"]) for r in summary_rows)
    overall_accuracy = _calc_accuracy(total_good, total_reps)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Sessions", f"{total_sessions}")
    c2.metric("Total Reps", f"{total_reps}")
    c3.metric("Right Reps", f"{total_good}")
    c4.metric("Wrong Reps", f"{total_bad}")
    c5.metric("Form Accuracy", f"{overall_accuracy}%")

    st.divider()

    summary_records = [
        {
            "Exercise": r["exercise_name"],
            "Sessions": int(r["sessions"]),
            "Sets": int(r["total_sets"]),
            "Total Reps": int(r["total_reps"]),
            "Right (Good Form)": int(r["good_reps"]),
            "Wrong (Bad Form)": int(r["bad_reps"]),
            "Accuracy (%)": _calc_accuracy(int(r["good_reps"]), int(r["total_reps"])),
        }
        for r in summary_rows
    ]
    summary_df = pd.DataFrame(summary_records)

    chart_left, chart_right = st.columns(2, gap="large")
    with chart_left:
        st.markdown("#### Right vs. Wrong Reps by Exercise")
        st.bar_chart(
            summary_df.set_index("Exercise")[["Right (Good Form)", "Wrong (Bad Form)"]],
            color=["#10B981", "#EF4444"],
        )
    with chart_right:
        st.markdown("#### Form Accuracy (%) by Exercise")
        st.bar_chart(
            summary_df.set_index("Exercise")[["Accuracy (%)"]],
            color=["#38BDF8"],
        )

    st.markdown("#### Exercise Breakdown")
    st.dataframe(summary_df, width="stretch", hide_index=True)

    st.divider()
    st.markdown("#### Session Log")

    exercise_names = sorted({r["exercise_name"] for r in rows})
    filter_col, export_col, clear_col = st.columns(
        [2, 1, 1], vertical_alignment="bottom"
    )
    with filter_col:
        selected_filter = st.selectbox(
            "Filter by Exercise",
            options=["All Exercises", *exercise_names],
            key="history_exercise_filter",
        )

    session_records = []
    for r in rows:
        if selected_filter != "All Exercises" and r["exercise_name"] != selected_filter:
            continue
        r_total = int(r["reps"])
        r_good = int(r["good_reps"])
        r_bad = int(r["bad_reps"])
        session_records.append(
            {
                "Date & Time": r["created_at"],
                "Exercise": r["exercise_name"],
                "Sets": int(r["sets"]),
                "Total Reps": r_total,
                "Right Reps": r_good,
                "Wrong Reps": r_bad,
                "Accuracy (%)": _calc_accuracy(r_good, r_total),
            }
        )

    sessions_df = pd.DataFrame(session_records)
    csv_bytes = sessions_df.to_csv(index=False).encode("utf-8")

    with export_col:
        st.download_button(
            "⬇️ Export CSV",
            data=csv_bytes,
            file_name="workout_history.csv",
            mime="text/csv",
            disabled=sessions_df.empty,
            width="stretch",
            key="export_history_csv_btn",
        )

    with clear_col:
        if st.button("🗑️ Clear History", width="stretch", key="clear_history_btn"):
            st.session_state["confirm_clear_history"] = True
            st.rerun()

    if st.session_state.get("confirm_clear_history", False):
        st.warning(
            "Are you sure you want to delete all workout history? This cannot be undone."
        )
        confirm_col, cancel_col = st.columns(2)
        with confirm_col:
            if st.button(
                "Yes, delete everything",
                type="primary",
                width="stretch",
                key="confirm_clear_history_btn",
            ):
                clear_user_exercises(user_id)
                st.session_state["confirm_clear_history"] = False
                st.session_state["history_cleared_notice"] = True
                st.rerun()
        with cancel_col:
            if st.button(
                "Cancel",
                width="stretch",
                key="cancel_clear_history_btn",
            ):
                st.session_state["confirm_clear_history"] = False
                st.rerun()

    if sessions_df.empty:
        st.info("No workout sessions match the selected filter.")
    else:
        st.dataframe(sessions_df, width="stretch", hide_index=True)
