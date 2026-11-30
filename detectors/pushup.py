from core.base_exercise import BaseExercise


class PushupDetector(BaseExercise):
    def __init__(self):
        super().__init__()
        self.reset()

    def reset(self):
        self._reset_rep_counters()
        self.elbow_angle = 0
        self.back_angle = 0
        self.body_alignment = "Plank Ready"

    def process(self, landmarks):
        """
        Expects MediaPipe Pose Landmarker `landmarks` list (33 normalized landmarks).
        Updates reps, good_reps, bad_reps, stage, elbow_angle, back_angle, and body_alignment.
        """
        if not landmarks or len(landmarks) < 29:
            return {
                "reps": self.reps,
                "good_reps": self.good_reps,
                "bad_reps": self.bad_reps,
                "stage": self.stage,
                "elbow_angle": self.elbow_angle,
                "back_angle": self.back_angle,
                "body_alignment": "No Body Detected",
            }

        # Pick the side (left vs right) with higher visibility
        shoulder, elbow, wrist, hip, ankle = self.get_side_points(
            landmarks, [11, 13, 15, 23, 27], [12, 14, 16, 24, 28]
        )

        # Calculate joint angles
        self.elbow_angle = int(self.calculate_angle(shoulder, elbow, wrist))
        self.back_angle = int(self.calculate_angle(shoulder, hip, ankle))
        form_error = self.back_angle < 155

        # Evaluate push-up depth and rep counting state machine
        if self.elbow_angle > 160:
            self.stage = "up"
            self._rep_had_form_error = False
            self.body_alignment = "Plank Ready"
        elif 95 < self.elbow_angle <= 160:
            if form_error:
                self._rep_had_form_error = True
            self.body_alignment = "Go Lower"
        elif self.elbow_angle <= 95:
            self.body_alignment = "Good Depth!"
            if self.stage == "up":
                self.stage = "down"
                self._record_rep(form_error)

        # Flag sagging or piked hips
        if form_error:
            self.body_alignment = "Keep Body Straight!"

        return {
            "reps": self.reps,
            "good_reps": self.good_reps,
            "bad_reps": self.bad_reps,
            "stage": self.stage,
            "elbow_angle": self.elbow_angle,
            "back_angle": self.back_angle,
            "body_alignment": self.body_alignment,
        }
