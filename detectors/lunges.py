from core.base_exercise import BaseExercise


class LungesDetector(BaseExercise):
    def __init__(self):
        super().__init__()
        self.reset()

    def reset(self):
        self._reset_rep_counters()
        self.front_knee_angle = 0
        self.torso_angle = 0
        self.hip_status = "Stand Straight"

    def process(self, landmarks):
        """
        Expects MediaPipe Pose Landmarker `landmarks` list (33 normalized landmarks).
        Updates reps, good_reps, bad_reps, stage, front_knee_angle, torso_angle, and hip_status.
        """
        if not landmarks or len(landmarks) < 29:
            return {
                "reps": self.reps,
                "good_reps": self.good_reps,
                "bad_reps": self.bad_reps,
                "stage": self.stage,
                "front_knee_angle": self.front_knee_angle,
                "torso_angle": self.torso_angle,
                "hip_status": "No Body Detected",
            }

        left_vis = self.side_visibility(landmarks, [23, 25, 27])
        right_vis = self.side_visibility(landmarks, [24, 26, 28])

        left_knee_angle = int(
            self.calculate_angle(
                self.get_point(landmarks, 23),
                self.get_point(landmarks, 25),
                self.get_point(landmarks, 27),
            )
        )
        right_knee_angle = int(
            self.calculate_angle(
                self.get_point(landmarks, 24),
                self.get_point(landmarks, 26),
                self.get_point(landmarks, 28),
            )
        )

        # Use the bent (front) knee when both legs are clearly visible, else fallback to the more visible side
        if left_vis >= 1.5 and right_vis >= 1.5:
            self.front_knee_angle = min(left_knee_angle, right_knee_angle)
        elif left_vis >= right_vis:
            self.front_knee_angle = left_knee_angle
        else:
            self.front_knee_angle = right_knee_angle

        # Pick the more visible side to measure upright torso lean from vertical
        shoulder, hip = self.get_side_points(landmarks, [11, 23], [12, 24])

        vertical_ref = [hip[0], hip[1] - 0.5]
        self.torso_angle = int(self.calculate_angle(vertical_ref, hip, shoulder))
        form_error = self.torso_angle > 30

        # Evaluate lunge depth and rep counting state machine
        if self.front_knee_angle > 160:
            self.stage = "up"
            self._rep_had_form_error = False
            self.hip_status = "Ready / Standing"
        elif 105 < self.front_knee_angle <= 160:
            if form_error:
                self._rep_had_form_error = True
            self.hip_status = "Lower Hips"
        elif self.front_knee_angle <= 105:
            self.hip_status = "Good Lunge Depth!"
            if self.stage == "up":
                self.stage = "down"
                self._record_rep(form_error)

        # Flag excessive forward torso lean
        if form_error:
            self.hip_status = "Keep Torso Upright!"

        return {
            "reps": self.reps,
            "good_reps": self.good_reps,
            "bad_reps": self.bad_reps,
            "stage": self.stage,
            "front_knee_angle": self.front_knee_angle,
            "torso_angle": self.torso_angle,
            "hip_status": self.hip_status,
        }
