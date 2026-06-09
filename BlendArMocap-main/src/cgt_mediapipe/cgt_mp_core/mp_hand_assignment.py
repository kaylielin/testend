class StableHandAssignment:
    """Assign MediaPipe hands to the rig-side hand driver slots.

    The video stream is mirrored before MediaPipe sees it. Rigify .L/.R bones
    face the viewer, so the right side of the mirrored camera image must drive
    the .L rig controls to stay visually consistent with the pose retargeter.
    """

    def __init__(self, mirror_to_rig=True, switch_frames=4, lost_frames=12):
        self.mirror_to_rig = mirror_to_rig
        self.switch_frames = switch_frames
        self.lost_frames = lost_frames
        self._single_side = None
        self._pending_side = None
        self._pending_count = 0
        self._empty_count = 0

    @staticmethod
    def landmark_center_x(landmarks):
        values = getattr(landmarks, "landmark", landmarks)
        xs = [landmark.x for landmark in values if hasattr(landmark, "x")]
        if not xs:
            return None
        return sum(xs) / len(xs)

    def side_from_label(self, label):
        if label == "Right":
            return "left" if self.mirror_to_rig else "right"
        if label == "Left":
            return "right" if self.mirror_to_rig else "left"
        return None

    def side_from_x(self, x_value):
        if x_value is None:
            return None
        if self.mirror_to_rig:
            return "left" if x_value >= 0.5 else "right"
        return "right" if x_value >= 0.5 else "left"

    def _hand_side(self, hand):
        label_side = self.side_from_label(hand.get("label"))
        if label_side is not None and hand.get("score", 0.0) >= 0.45:
            return label_side
        return self.side_from_x(hand.get("x"))

    def _stable_single_side(self, candidate):
        if candidate is None:
            return self._single_side

        if self._single_side is None:
            self._single_side = candidate
            self._pending_side = None
            self._pending_count = 0
            return candidate

        if candidate == self._single_side:
            self._pending_side = None
            self._pending_count = 0
            return candidate

        if candidate == self._pending_side:
            self._pending_count += 1
        else:
            self._pending_side = candidate
            self._pending_count = 1

        if self._pending_count >= self.switch_frames:
            self._single_side = candidate
            self._pending_side = None
            self._pending_count = 0

        return self._single_side

    def assign(self, hands):
        left_hands, right_hands = [], []
        hands = [hand for hand in hands if hand.get("data")]

        if not hands:
            self._empty_count += 1
            if self._empty_count >= self.lost_frames:
                self._single_side = None
                self._pending_side = None
                self._pending_count = 0
            return left_hands, right_hands

        self._empty_count = 0

        if len(hands) == 1:
            side = self._stable_single_side(self._hand_side(hands[0]))
            if side == "left":
                left_hands.append(hands[0]["data"])
            elif side == "right":
                right_hands.append(hands[0]["data"])
            return left_hands, right_hands

        self._single_side = None
        self._pending_side = None
        self._pending_count = 0

        assigned = {}
        for hand in sorted(hands, key=lambda item: item.get("score", 0.0), reverse=True):
            side = self._hand_side(hand)
            if side is not None and side not in assigned:
                assigned[side] = hand["data"]

        missing = [side for side in ("left", "right") if side not in assigned]
        if missing:
            sorted_by_x = sorted(
                [hand for hand in hands if hand["data"] not in assigned.values()],
                key=lambda item: item.get("x", 0.5),
                reverse=self.mirror_to_rig,
            )
            for side, hand in zip(missing, sorted_by_x):
                assigned[side] = hand["data"]

        if "left" in assigned:
            left_hands.append(assigned["left"])
        if "right" in assigned:
            right_hands.append(assigned["right"])
        return left_hands, right_hands
