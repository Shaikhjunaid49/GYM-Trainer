from core.base_exercise import BaseExercise


class BicepsDetector(BaseExercise):
    def __init__(self):
        super().__init__()
        self.reset()

    def reset(self):
        self._reset_rep_counters()
        self.elbow_angle = 0
        self.shoulder_angle = 0
        self.swing_status = "Elbow Stable"
        self.extension_status = "Arms Down"

    def process(self, landmarks):
        """
        Expects MediaPipe Pose Landmarker `landmarks` list (33 normalized landmarks).
        Updates reps, good_reps, bad_reps, stage, elbow_angle, shoulder_angle,
        swing_status, and extension_status.
        """
        if not landmarks or len(landmarks) < 25:
            return {
                "reps": self.reps,
                "good_reps": self.good_reps,
                "bad_reps": self.bad_reps,
                "stage": self.stage,
                "elbow_angle": self.elbow_angle,
                "shoulder_angle": self.shoulder_angle,
                "swing_status": "No Body Detected",
                "extension_status": "No Body Detected",
            }

        # Pick the side (left vs right) with higher visibility
        shoulder, elbow, wrist, hip = self.get_side_points(
            landmarks, [11, 13, 15, 23], [12, 14, 16, 24]
        )

        # Calculate joint angles
        self.elbow_angle = int(self.calculate_angle(shoulder, elbow, wrist))
        self.shoulder_angle = int(self.calculate_angle(hip, shoulder, elbow))
        form_error = self.shoulder_angle > 35

        # Evaluate curl range of motion and rep counting state machine
        if self.elbow_angle > 155:
            self.stage = "down"
            self._rep_had_form_error = False
            self.extension_status = "Full Extension"
        elif 50 < self.elbow_angle <= 155:
            if form_error:
                self._rep_had_form_error = True
            self.extension_status = "Curl Higher"
        elif self.elbow_angle <= 50:
            self.extension_status = "Good Contraction!"
            if self.stage == "down":
                self.stage = "up"
                self._record_rep(form_error)

        # Flag elbow swinging forward away from the torso
        if form_error:
            self.swing_status = "Keep Elbow Still!"
        else:
            self.swing_status = "Elbow Stable"

        return {
            "reps": self.reps,
            "good_reps": self.good_reps,
            "bad_reps": self.bad_reps,
            "stage": self.stage,
            "elbow_angle": self.elbow_angle,
            "shoulder_angle": self.shoulder_angle,
            "swing_status": self.swing_status,
            "extension_status": self.extension_status,
        }
