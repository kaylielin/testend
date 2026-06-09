from . import cv_stream, mp_detector_node
from .mp_tasks_adapter import (
    TaskProcessor,
    get_model_path,
    mp_python,
    vision,
)


class PoseDetector(mp_detector_node.DetectorNode):
    def __init__(self, stream, pose_model_complexity: int = 1, min_detection_confidence: float = 0.7):
        mp_detector_node.DetectorNode.__init__(self, stream)
        self.pose_model_complexity = pose_model_complexity
        self.min_detection_confidence = min_detection_confidence
        options = vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=get_model_path("pose")),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=self.min_detection_confidence,
            min_pose_presence_confidence=self.min_detection_confidence,
            min_tracking_confidence=0.5,
        )
        self.processor = TaskProcessor(vision.PoseLandmarker.create_from_options(options))

    def update(self, data, frame):
        return self.exec_detection(self.processor), frame

    def detected_data(self, mp_res):
        return self.cvt2landmark_array(mp_res.pose_world_landmarks[0])

    def empty_data(self):
        return []

    def contains_features(self, mp_res):
        if not mp_res.pose_world_landmarks:
            return False
        return True

    def draw_result(self, s, mp_res, mp_drawings):
        mp_drawings.draw_landmarks(
            s.frame,
            mp_res.pose_landmarks[0],
            vision.PoseLandmarksConnections.POSE_LANDMARKS,
            landmark_drawing_spec=self.drawing_style.get_default_pose_landmarks_style())


# region manual tests
if __name__ == '__main__':
    from . import cv_stream
    from ...cgt_core.cgt_calculators_nodes import mp_calc_pose_rot
    detector = PoseDetector(cv_stream.Stream(0))
    calc = mp_calc_pose_rot.PoseRotationCalculator()
    frame = 0
    for _ in range(50):
        frame += 1
        data, frame = detector.update(None, frame)
        data, frame = calc.update(data, frame)
        print(data)

    del detector
# endregion
