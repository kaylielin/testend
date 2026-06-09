from . import cv_stream, mp_detector_node
from .mp_tasks_adapter import (
    TaskProcessor,
    get_model_path,
    mp_python,
    vision,
)
from .mp_hand_assignment import StableHandAssignment
import ssl
ssl._create_default_https_context = ssl._create_unverified_context


class HolisticDetector(mp_detector_node.DetectorNode):
    def __init__(self, stream, model_complexity: int = 1,
                 min_detection_confidence: float = .7, refine_face_landmarks: bool = False,
                 mirror_hands_to_rig: bool = True):

        mp_detector_node.DetectorNode.__init__(self, stream)
        self.model_complexity = model_complexity
        self.min_detection_confidence = min_detection_confidence
        self.refine_face_landmarks = refine_face_landmarks
        self.hand_assignment = StableHandAssignment(mirror_hands_to_rig)
        options = vision.HolisticLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=get_model_path("holistic")),
            running_mode=vision.RunningMode.VIDEO,
            min_face_detection_confidence=self.min_detection_confidence,
            min_face_landmarks_confidence=self.min_detection_confidence,
            min_pose_detection_confidence=self.min_detection_confidence,
            min_pose_landmarks_confidence=self.min_detection_confidence,
            min_hand_landmarks_confidence=self.min_detection_confidence,
            output_face_blendshapes=False,
            output_segmentation_mask=False,
        )
        self.processor = TaskProcessor(vision.HolisticLandmarker.create_from_options(options))

    def update(self, data, frame):
        return self.exec_detection(self.processor), frame

    def empty_data(self):
        return [[[], []], [[[]]], []]

    def detected_data(self, mp_res):
        face, pose = [], []
        if mp_res.pose_landmarks:
            pose_source = mp_res.pose_world_landmarks or mp_res.pose_landmarks
            pose = self.cvt2landmark_array(pose_source)
        if mp_res.face_landmarks:
            face = self.cvt2landmark_array(mp_res.face_landmarks)

        hands = []
        if mp_res.left_hand_landmarks:
            l_hand_source = mp_res.left_hand_world_landmarks or mp_res.left_hand_landmarks
            hands.append({
                "data": self.cvt2landmark_array(l_hand_source),
                "label": "Left",
                "score": 1.0,
                "x": StableHandAssignment.landmark_center_x(mp_res.left_hand_landmarks),
            })
        if mp_res.right_hand_landmarks:
            r_hand_source = mp_res.right_hand_world_landmarks or mp_res.right_hand_landmarks
            hands.append({
                "data": self.cvt2landmark_array(r_hand_source),
                "label": "Right",
                "score": 1.0,
                "x": StableHandAssignment.landmark_center_x(mp_res.right_hand_landmarks),
            })

        l_hand, r_hand = self.hand_assignment.assign(hands)
        return [[l_hand, r_hand], [face], pose]

    def contains_features(self, mp_res):
        return bool(
            mp_res.pose_landmarks
            or mp_res.face_landmarks
            or mp_res.left_hand_landmarks
            or mp_res.right_hand_landmarks
        )

    def draw_result(self, s, mp_res, mp_drawings):
        if mp_res.face_landmarks:
            mp_drawings.draw_landmarks(
                s.frame,
                mp_res.face_landmarks,
                vision.FaceLandmarksConnections.FACE_LANDMARKS_CONTOURS,
                landmark_drawing_spec=None,
                connection_drawing_spec=self.drawing_style
                    .get_default_face_mesh_contours_style())
        if mp_res.pose_landmarks:
            mp_drawings.draw_landmarks(
                s.frame,
                mp_res.pose_landmarks,
                vision.PoseLandmarksConnections.POSE_LANDMARKS,
                landmark_drawing_spec=self.drawing_style
                    .get_default_pose_landmarks_style())
        if mp_res.left_hand_landmarks:
            mp_drawings.draw_landmarks(
                s.frame,
                mp_res.left_hand_landmarks,
                vision.HandLandmarksConnections.HAND_CONNECTIONS,
                landmark_drawing_spec=self.drawing_style.get_default_hand_landmarks_style(),
                connection_drawing_spec=self.drawing_style.get_default_hand_connections_style(),
            )
        if mp_res.right_hand_landmarks:
            mp_drawings.draw_landmarks(
                s.frame,
                mp_res.right_hand_landmarks,
                vision.HandLandmarksConnections.HAND_CONNECTIONS,
                landmark_drawing_spec=self.drawing_style.get_default_hand_landmarks_style(),
                connection_drawing_spec=self.drawing_style.get_default_hand_connections_style(),
            )


if __name__ == '__main__':
    detection_type = "image"
    detector = HolisticDetector(cv_stream.Stream(0))

    frame = 0
    for _ in range(15):
        frame += 1
        detector.update(None, frame)

    del detector
# endregion
