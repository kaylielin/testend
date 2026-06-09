from .mp_detector_node import DetectorNode
from .mp_tasks_adapter import (
    TaskProcessor,
    get_model_path,
    mp_python,
    vision,
)


class FaceDetector(DetectorNode):
    def __init__(self, stream, refine_face_landmarks: bool = False, min_detection_confidence: float = 0.7):
        DetectorNode.__init__(self, stream)
        self.refine_face_landmarks = refine_face_landmarks
        self.min_detection_confidence = min_detection_confidence
        options = vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=get_model_path("face")),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=self.min_detection_confidence,
            min_face_presence_confidence=self.min_detection_confidence,
            min_tracking_confidence=0.5,
        )
        self.processor = TaskProcessor(vision.FaceLandmarker.create_from_options(options))

    def update(self, data, frame):
        return self.exec_detection(self.processor), frame

    def empty_data(self):
        return [[[]]]

    def detected_data(self, mp_res):
        return [self.cvt2landmark_array(landmark) for landmark in mp_res.face_landmarks]

    def contains_features(self, mp_res):
        if not mp_res.face_landmarks:
            return False
        return True

    @staticmethod
    def get_custom_face_mesh_contours_style(drawing_style):
        return drawing_style.get_default_face_mesh_contours_style()

    def draw_result(self, s, mp_res, mp_drawings):
        """Draws the landmarks and the connections on the image."""
        for face_landmarks in mp_res.face_landmarks:
            self.drawing_utils.draw_landmarks(
                image=self.stream.frame,
                landmark_list=face_landmarks,
                connections=vision.FaceLandmarksConnections.FACE_LANDMARKS_CONTOURS,
                connection_drawing_spec=self.get_custom_face_mesh_contours_style(self.drawing_style),
                landmark_drawing_spec=None)

                # image=self.stream.frame,
                # landmark_list=face_landmarks,
                # connections=self.solution.FACEMESH_IRISES,
                # landmark_drawing_spec=None,
                # connection_drawing_spec=self.drawing_style.get_default_face_mesh_iris_connections_style())


# region manual tests
if __name__ == '__main__':
    from . import cv_stream
    from ...cgt_core.cgt_calculators_nodes import mp_calc_face_rot
    detector = FaceDetector(cv_stream.Stream(0))
    calc = mp_calc_face_rot.FaceRotationCalculator()
    frame = 0
    for _ in range(50):
        frame += 1
        data, frame = detector.update(None, frame)
        data, frame = calc.update(data, frame)

    del detector
# endregion
