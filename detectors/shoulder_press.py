from core.base_exercise import BaseExercise


class ShoulderPressDetector(BaseExercise):
    def __init__(self):
        super().__init__()
        self.reset()

    def reset(self):
        self._reset_rep_counters()
        self.elbow_angle = 0
        self.shoulder_angle = 0
        self.back_angle = 0
        self.extension_status = "Raise Arms to Start"
        self.back_arch_status = "Good Posture"

    def process(self, landmarks):
        """
        Expects MediaPipe Pose Landmarker `landmarks` list (33 normalized landmarks).
        Updates reps, good_reps, bad_reps, stage, elbow_angle, shoulder_angle, back_angle,
        extension_status, and back_arch_status.
        """
        if not landmarks or len(landmarks) < 25:
            return {
                "reps": self.reps,
                "good_reps": self.good_reps,
                "bad_reps": self.bad_reps,
                "stage": self.stage,
                "elbow_angle": self.elbow_angle,
                "shoulder_angle": self.shoulder_angle,
                "back_angle": self.back_angle,
                "extension_status": "No Body Detected",
                "back_arch_status": "No Body Detected",
            }

        # Pick the side (left vs right) with higher visibility
        shoulder, elbow, wrist, hip = self.get_side_points(
            landmarks, [11, 13, 15, 23], [12, 14, 16, 24]
        )

        # Calculate joint angles
        self.elbow_angle = int(self.calculate_angle(shoulder, elbow, wrist))
        self.shoulder_angle = int(self.calculate_angle(hip, shoulder, elbow))

        vertical_ref = [hip[0], hip[1] - 0.5]
        torso_lean = int(self.calculate_angle(vertical_ref, hip, shoulder))
        self.back_angle = 180 - torso_lean
        form_error = torso_lean > 20

        # Evaluate overhead press extension and rep counting state machine
        if wrist[1] > shoulder[1] and self.shoulder_angle < 55:
            self.stage = None
            self._rep_had_form_error = False
            self.extension_status = "Raise Arms to Start"
        elif self.elbow_angle <= 105:
            self.stage = "down"
            self._rep_had_form_error = False
            self.extension_status = "Ready to Press"
        elif 105 < self.elbow_angle <= 155:
            if form_error:
                self._rep_had_form_error = True
            self.extension_status = "Press Higher"
        elif self.elbow_angle > 155 and self.shoulder_angle > 135 and wrist[1] < shoulder[1]:
            self.extension_status = "Full Lockout!"
            if self.stage == "down":
                self.stage = "up"
                self._record_rep(form_error)
        else:
            if form_error:
                self._rep_had_form_error = True
            self.extension_status = "Press Overhead"

        # Flag excessive lower back arch / backward lean
        if form_error:
            self.back_arch_status = "Avoid Back Arch!"
        else:
            self.back_arch_status = "Good Posture"

        return {
            "reps": self.reps,
            "good_reps": self.good_reps,
            "bad_reps": self.bad_reps,
            "stage": self.stage,
            "elbow_angle": self.elbow_angle,
            "shoulder_angle": self.shoulder_angle,
            "back_angle": self.back_angle,
            "extension_status": self.extension_status,
            "back_arch_status": self.back_arch_status,
        }
