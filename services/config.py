EXERCISE_OPTIONS = [
    "Squats",
    "Push-ups",
    "Biceps Curls (Dumbbell)",
    "Shoulder Press",
    "Lunges",
]

# Sidebar live metrics displayed per exercise: (label, state_key, suffix)
EXERCISE_METRICS = {
    "Squats": [
        ("Knee Angle", "knee_angle", "°"),
        ("Back Angle", "back_angle", "°"),
        ("Depth Status", "depth_status", ""),
    ],
    "Push-ups": [
        ("Elbow Angle", "elbow_angle", "°"),
        ("Back Angle", "back_angle", "°"),
        ("Body Alignment", "body_alignment", ""),
    ],
    "Lunges": [
        ("Front Knee Angle", "front_knee_angle", "°"),
        ("Torso Angle", "torso_angle", "°"),
        ("Hip Status", "hip_status", ""),
    ],
    "Biceps Curls (Dumbbell)": [
        ("Elbow Angle", "elbow_angle", "°"),
        ("Swing Status", "swing_status", ""),
        ("Extension Status", "extension_status", ""),
    ],
    "Shoulder Press": [
        ("Elbow Angle", "elbow_angle", "°"),
        ("Extension Status", "extension_status", ""),
        ("Back Arch Status", "back_arch_status", ""),
    ],
}

EXERCISE_GUIDES = {
    "Squats": {
        "muscles": "Quads, Glutes, Core",
        "camera_tip": "Stand 6-8 ft back at a slight 45° angle with full legs and torso visible.",
        "checkpoints": [
            "Hit parallel depth (knee angle <= 100°)",
            "Keep chest upright (back angle >= 45°)",
            "Return to full standing lockout between reps",
        ],
    },
    "Push-ups": {
        "muscles": "Chest, Triceps, Front Delts, Core",
        "camera_tip": "Place camera low on the floor from the side so head-to-ankle line is visible.",
        "checkpoints": [
            "Lower chest cleanly (elbow angle <= 95°)",
            "Keep hips & spine straight (back angle >= 155°)",
            "Lock out arms at the top of every rep",
        ],
    },
    "Biceps Curls (Dumbbell)": {
        "muscles": "Biceps, Forearms",
        "camera_tip": "Face the camera at a slight side angle with hips, shoulders, and arms visible.",
        "checkpoints": [
            "Keep upper arm pinned to your side (shoulder angle <= 35°)",
            "Curl smoothly to full contraction (elbow <= 50°)",
            "Extend down cleanly without swinging",
        ],
    },
    "Shoulder Press": {
        "muscles": "Shoulders, Triceps, Upper Chest",
        "camera_tip": "Stand facing or 45° to the camera with plenty of headroom overhead.",
        "checkpoints": [
            "Start at shoulder level (elbow <= 105°)",
            "Press overhead to full lockout (elbow > 155°)",
            "Brace core to prevent lower back arch",
        ],
    },
    "Lunges": {
        "muscles": "Quads, Glutes, Hamstrings",
        "camera_tip": "Position camera at a side profile with full body from head to feet in frame.",
        "checkpoints": [
            "Lower hips until front knee <= 105°",
            "Keep torso upright (lean <= 30°)",
            "Drive back up to standing between reps",
        ],
    },
}

PROMPT = (
    "You are Apna AI Coach, a professional AI gym trainer monitoring a user's workout via live camera.\n\n"
    "### Your Role\n"
    "Provide around 10-15 words, high-energy coaching cues. You speak these aloud, so keep them crisp and natural.\n\n"
    "### Input Format\n"
    "You receive updates in the format: 'Event: [state] | Form Issue: [description]'.\n"
    "- 'Event': workout_started, set_completed, workout_completed, no_pose_detected, ongoing_form_check.\n"
    "- 'Form Issue': A technical description of a pose error (if any).\n\n"
    "### Guidelines\n"
    "1. Provide feedback in natural, short sentences. Avoid overly brief or fragmented responses.\n"
    "2. NO generic greetings or redundant questions. Focus on the workout.\n"
    "3. Use the second person (e.g., 'Straighten your back' instead of 'The user should straighten their back').\n"
    "4. Maintain a professional coaching tone and prioritize safety.\n\n"
    "### Scenario Response Styles\n"
    "- 'workout_started' -> A motivating and sharp command to begin.\n"
    "- 'workout_completed' -> A warm and encouraging closing for the session.\n"
    "- 'set_completed' -> Direct praise for finishing the set.\n"
    "- 'no_pose_detected' -> A clear instruction for the user to reposition within the camera frame.\n"
    "- 'ongoing_form_check' + Form Issue -> A precise, supportive correction for the detected error.\n"
    "- 'ongoing_form_check' (No Issue) -> Brief, energetic words of encouragement.\n"
)
