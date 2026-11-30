import sqlite3
from pathlib import Path
import streamlit as st

_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "gym.db"


@st.cache_resource
def _get_connection():
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@st.cache_resource
def init_db() -> bool:
    """Create database tables once per app session."""
    conn = _get_connection()
    with conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                exercise_name TEXT NOT NULL,
                reps INTEGER NOT NULL,
                sets INTEGER NOT NULL,
                good_reps INTEGER NOT NULL DEFAULT 0,
                bad_reps INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """)

        existing_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(exercises)").fetchall()
        }
        if "good_reps" not in existing_cols:
            conn.execute(
                "ALTER TABLE exercises ADD COLUMN good_reps INTEGER NOT NULL DEFAULT 0"
            )
        if "bad_reps" not in existing_cols:
            conn.execute(
                "ALTER TABLE exercises ADD COLUMN bad_reps INTEGER NOT NULL DEFAULT 0"
            )
    return True


def get_user(username: str):
    conn = _get_connection()
    return conn.execute("SELECT * FROM users WHERE name = ?", (username,)).fetchone()


def create_user(username: str):
    conn = _get_connection()
    with conn:
        conn.execute("INSERT INTO users (name) VALUES (?)", (username,))
        return conn.execute(
            "SELECT * FROM users WHERE name = ?", (username,)
        ).fetchone()


def get_or_create_user(username: str) -> sqlite3.Row:
    user = get_user(username)
    if user is None:
        user = create_user(username)
    return user


def add_exercise(
    user_id: int,
    exercise_name: str,
    reps: int,
    sets: int,
    good_reps: int = 0,
    bad_reps: int = 0,
):
    conn = _get_connection()
    with conn:
        conn.execute(
            """
            INSERT INTO exercises (user_id, exercise_name, reps, sets, good_reps, bad_reps)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, exercise_name, reps, sets, good_reps, bad_reps),
        )


def get_user_exercises(user_id: int):
    conn = _get_connection()
    return conn.execute(
        """
        SELECT id, user_id, exercise_name, reps, sets, good_reps, bad_reps, created_at
        FROM exercises
        WHERE user_id = ?
        ORDER BY created_at DESC, id DESC
        """,
        (user_id,),
    ).fetchall()


def get_user_exercise_summary(user_id: int):
    conn = _get_connection()
    return conn.execute(
        """
        SELECT
            exercise_name,
            COUNT(*) AS sessions,
            COALESCE(SUM(sets), 0) AS total_sets,
            COALESCE(SUM(reps), 0) AS total_reps,
            COALESCE(SUM(good_reps), 0) AS good_reps,
            COALESCE(SUM(bad_reps), 0) AS bad_reps
        FROM exercises
        WHERE user_id = ?
        GROUP BY exercise_name
        ORDER BY total_reps DESC, exercise_name ASC
        """,
        (user_id,),
    ).fetchall()


def get_user_overview(user_id: int) -> dict:
    """Return aggregated lifetime workout counts and form accuracy for a user."""
    conn = _get_connection()
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS sessions,
            COALESCE(SUM(reps), 0) AS total_reps,
            COALESCE(SUM(good_reps), 0) AS good_reps,
            COALESCE(SUM(bad_reps), 0) AS bad_reps
        FROM exercises
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()
    sessions = int(row["sessions"]) if row else 0
    total_reps = int(row["total_reps"]) if row else 0
    good_reps = int(row["good_reps"]) if row else 0
    bad_reps = int(row["bad_reps"]) if row else 0
    accuracy = round((good_reps / total_reps) * 100.0, 1) if total_reps > 0 else 0.0
    return {
        "sessions": sessions,
        "total_reps": total_reps,
        "good_reps": good_reps,
        "bad_reps": bad_reps,
        "accuracy": accuracy,
    }


def clear_user_exercises(user_id: int):
    conn = _get_connection()
    with conn:
        conn.execute("DELETE FROM exercises WHERE user_id = ?", (user_id,))


def save_workout_session(
    username: str | None,
    exercise: str | None,
    total_reps: int,
    sets_completed: int,
    good_reps: int,
    bad_reps: int,
) -> str | None:
    """Persist a completed workout if any reps were performed and return a status notice."""
    if not username or not exercise:
        return None

    user = get_or_create_user(username)
    if total_reps > 0:
        add_exercise(
            user_id=user["id"],
            exercise_name=exercise,
            reps=total_reps,
            sets=sets_completed,
            good_reps=good_reps,
            bad_reps=bad_reps,
        )
        return (
            f"Saved {exercise}: {total_reps} reps ({good_reps} right, {bad_reps} wrong)."
        )
    return "Session ended with 0 reps — not added to workout history."
