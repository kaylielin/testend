from .mp_detector_node import DetectorNode
from . import cv_stream
from .mp_tasks_adapter import (
    TaskProcessor,
    get_model_path,
    mp_python,
    vision,
)
from .mp_hand_assignment import StableHandAssignment
from ...cgt_core.cgt_utils import cgt_timers


class HandDetector(DetectorNode):
    def __init__(self, stream, hand_model_complexity: int = 1,
                 min_detection_confidence: float = .7, mirror_hands_to_rig: bool = True):
        DetectorNode.__init__(self, stream)
        self.hand_model_complexity = hand_model_complexity
        self.min_detection_confidence = min_detection_confidence
        self.hand_assignment = StableHandAssignment(mirror_hands_to_rig)
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=get_model_path("hand")),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2,
            min_hand_detection_confidence=self.min_detection_confidence,
            min_hand_presence_confidence=self.min_detection_confidence,
            min_tracking_confidence=0.5,
        )
        self.processor = TaskProcessor(vision.HandLandmarker.create_from_options(options))

    def update(self, data, frame):
        return self.exec_detection(self.processor), frame

    @staticmethod
    def cvt_hand_orientation(orientation):
        if not orientation:
            return None

        return [
            [
                idx,
                categories[0].category_name if len(categories) > 0 else None,
                categories[0].score if len(categories) > 0 else 0.0,
            ]
            for idx, categories in enumerate(orientation)
        ]

    def empty_data(self):
        return [[], []]

    def detected_data(self, mp_res):
        orientation = {
            item[0]: item
            for item in (self.cvt_hand_orientation(mp_res.handedness) or [])
        }
        hands = []
        for idx, hand in enumerate(mp_res.hand_world_landmarks):
            _idx, label, score = orientation.get(idx, (idx, None, 0.0))
            image_landmarks = mp_res.hand_landmarks[idx] if idx < len(mp_res.hand_landmarks) else None
            hands.append({
                "data": self.cvt2landmark_array(hand),
                "label": label,
                "score": score,
                "x": StableHandAssignment.landmark_center_x(image_landmarks),
            })

        left_hand_data, right_hand_data = self.hand_assignment.assign(hands)
        return [left_hand_data, right_hand_data]

    def contains_features(self, mp_res):
        if not mp_res.hand_landmarks and not mp_res.handedness:
            return False
        return True

    def draw_result(self, s, mp_res, mp_drawings):
        for hand in mp_res.hand_landmarks:
            mp_drawings.draw_landmarks(
                s.frame,
                hand,
                vision.HandLandmarksConnections.HAND_CONNECTIONS,
                landmark_drawing_spec=self.drawing_style.get_default_hand_landmarks_style(),
                connection_drawing_spec=self.drawing_style.get_default_hand_connections_style(),
            )


if __name__ == '__main__':
    import logging
    from ...cgt_core.cgt_calculators_nodes import mp_calc_hand_rot
    from ...cgt_core.cgt_patterns import cgt_nodes
    logging.getLogger().setLevel(logging.DEBUG)

    chain = cgt_nodes.NodeChain()

    # Get detector and premade chain
    detector = HandDetector(cv_stream.Stream(0))
    calc = mp_calc_hand_rot.HandRotationCalculator()

    chain.append(detector)
    chain.append(calc)

    frame, data = 0, []
    for _ in range(50):
        frame += 1
        data, frame = chain.update(data, frame)
    del detector
# endregion
