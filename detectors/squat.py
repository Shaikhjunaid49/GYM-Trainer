from core.base_exercise import BaseExercise


class SquatDetector(BaseExercise):
    def __init__(self):
        super().__init__()
        self.reset()

    def reset(self):
        self._reset_rep_counters()
        self.knee_angle = 0
        self.back_angle = 0
        self.depth_status = "Stand Straight"

    def process(self, landmarks):
        """
        Expects MediaPipe Pose Landmarker `landmarks` list (33 normalized landmarks).
        Updates reps, good_reps, bad_reps, stage, knee_angle, back_angle, and depth_status.
        """
        if not landmarks or len(landmarks) < 29:
            return {
                "reps": self.reps,
                "good_reps": self.good_reps,
                "bad_reps": self.bad_reps,
                "stage": self.stage,
                "knee_angle": self.knee_angle,
                "back_angle": self.back_angle,
                "depth_status": "No Body Detected",
            }

        # Pick the side (left vs right) with higher visibility
        shoulder, hip, knee, ankle = self.get_side_points(
            landmarks,
            [11, 23, 25, 27],
            [12, 24, 26, 28],
            vis_left=[23, 25, 27],
            vis_right=[24, 26, 28],
        )

        # Calculate joint angles
        self.knee_angle = int(self.calculate_angle(hip, knee, ankle))
        self.back_angle = int(self.calculate_angle(shoulder, hip, knee))
        form_error = self.back_angle < 45

        # Evaluate squat depth and rep counting state machine
        if self.knee_angle > 160:
            self.stage = "up"
            self._rep_had_form_error = False
            self.depth_status = "Ready / Standing"
        elif 100 < self.knee_angle <= 160:
            if form_error:
                self._rep_had_form_error = True
            self.depth_status = "Go Lower"
        elif self.knee_angle <= 100:
            self.depth_status = "Good Depth!"
            if self.stage == "up":
                self.stage = "down"
                self._record_rep(form_error)

        # Flag excessive forward lean
        if form_error:
            self.depth_status = "Keep Chest Up!"

        return {
            "reps": self.reps,
            "good_reps": self.good_reps,
            "bad_reps": self.bad_reps,
            "stage": self.stage,
            "knee_angle": self.knee_angle,
            "back_angle": self.back_angle,
            "depth_status": self.depth_status,
        }
