from abc import ABC, abstractmethod
import math


class BaseExercise(ABC):
    def __init__(self):
        self.reps = 0
        self.good_reps = 0
        self.bad_reps = 0
        self.stage = None
        self._rep_had_form_error = False

    def _reset_rep_counters(self):
        self.reps = 0
        self.good_reps = 0
        self.bad_reps = 0
        self.stage = None
        self._rep_had_form_error = False

    def restore_counts(self, reps: int = 0, good_reps: int = 0, bad_reps: int = 0):
        """Restore saved rep counters after a Streamlit rerun during an active workout."""
        self.reps = max(0, int(reps))
        self.good_reps = max(0, int(good_reps))
        self.bad_reps = max(0, int(bad_reps))

    def _record_rep(self, has_form_error: bool = False):
        self.reps += 1
        if self._rep_had_form_error or has_form_error:
            self.bad_reps += 1
        else:
            self.good_reps += 1
        self._rep_had_form_error = False

    def calculate_angle(self, a, b, c):
        ax, ay = a[0] - b[0], a[1] - b[1]
        bx, by = c[0] - b[0], c[1] - b[1]

        dot = ax * bx + ay * by
        mag_a = (ax ** 2 + ay ** 2) ** 0.5
        mag_c = (bx ** 2 + by ** 2) ** 0.5

        if mag_a * mag_c == 0:
            return 0.0

        cosine_angle = max(-1.0, min(1.0, dot / (mag_a * mag_c)))
        return math.degrees(math.acos(cosine_angle))

    def get_point(self, landmarks, idx):
        p = landmarks[idx]
        return [p.x, p.y]

    def side_visibility(self, landmarks, indices):
        return sum((getattr(landmarks[i], "visibility", 1.0) or 0.0) for i in indices)

    def choose_side(self, landmarks, left_indices, right_indices):
        """Return True if the left-side landmarks are at least as visible as the right side."""
        return self.side_visibility(landmarks, left_indices) >= self.side_visibility(
            landmarks, right_indices
        )

    def get_side_points(
        self, landmarks, left_indices, right_indices, vis_left=None, vis_right=None
    ):
        """Return 2D coordinates for whichever body side has higher landmark visibility."""
        use_left = self.choose_side(
            landmarks,
            vis_left if vis_left is not None else left_indices,
            vis_right if vis_right is not None else right_indices,
        )
        indices = left_indices if use_left else right_indices
        return [self.get_point(landmarks, i) for i in indices]

    @abstractmethod
    def process(self, landmarks):
        pass

    @abstractmethod
    def reset(self):
        pass
