import bpy
import logging
import copy
import numbers
from typing import Optional
from pathlib import Path
from ..cgt_core.cgt_patterns import cgt_nodes
from ..cgt_core.cgt_naming import cgt_defaults


class WM_CGT_MP_modal_detection_operator(bpy.types.Operator):
    bl_label = "Feature Detection Operator"
    bl_idname = "wm.cgt_feature_detection_operator"
    bl_description = "Detect solution in Stream."

    _timer: Optional[bpy.types.Timer] = None
    node_chain: Optional[cgt_nodes.NodeChain] = None
    frame: int = 1
    key_step: int = 1
    memo: list
    stream_memo = None

    def get_chain(self, stream) -> Optional[cgt_nodes.NodeChain]:
        from ..cgt_core import cgt_core_chains
        from .cgt_mp_core import mp_hand_detector, mp_face_detector, mp_pose_detector, mp_holistic_detector

        # create new node chain
        node_chain = cgt_nodes.NodeChain()

        input_node = None
        chain_template = None

        logging.debug(f"{self.user.enum_detection_type}")
        mirror_hands_to_rig = getattr(self.user, "mirror_hands_to_rig", True)
        if self.user.enum_detection_type == 'HAND':
            input_node = mp_hand_detector.HandDetector(
                stream, self.user.hand_model_complexity,
                self.user.min_detection_confidence, mirror_hands_to_rig
            )
            chain_template = cgt_core_chains.HandNodeChain()

        elif self.user.enum_detection_type == 'POSE':
            input_node = mp_pose_detector.PoseDetector(
                stream, self.user.pose_model_complexity, self.user.min_detection_confidence
            )
            chain_template = cgt_core_chains.PoseNodeChain()

        elif self.user.enum_detection_type == 'FACE':
            input_node = mp_face_detector.FaceDetector(
                stream, self.user.refine_face_landmarks, self.user.min_detection_confidence
            )
            chain_template = cgt_core_chains.FaceNodeChain()

        elif self.user.enum_detection_type == 'HOLISTIC':
            input_node = mp_holistic_detector.HolisticDetector(
                stream, self.user.holistic_model_complexity,
                self.user.min_detection_confidence,
                self.user.refine_face_landmarks, mirror_hands_to_rig
            )
            chain_template = cgt_core_chains.HolisticNodeChainGroup()

        if input_node is None or chain_template is None:
            self.report(
                {'ERROR'}, f"Setting up nodes failed: Input: {input_node}, Chain: {chain_template}")
            return None

        node_chain.append(input_node)
        node_chain.append(chain_template)

        logging.info(f"{node_chain}")
        return node_chain

    def get_stream(self):
        from .cgt_mp_core import cv_stream
        self.key_step = self.user.key_frame_step

        self.frame = bpy.context.scene.frame_current
        if self.user.detection_input_type == 'movie':
            mov_path = bpy.path.abspath(self.user.mov_data_path)
            logging.info(f"Path to mov: {mov_path}")
            if not Path(mov_path).is_file():
                self.user.modal_active = False
                logging.error(f"GIVEN PATH IS NOT VALID {mov_path}")
                return {'FINISHED'}

            stream = cv_stream.Stream(str(mov_path), "Movie Detection")

        else:
            camera_index = self.user.webcam_input_device
            dim = self.user.enum_stream_dim
            dimensions = {
                'sd': (720, 480),
                'hd': (1240, 720),
                'fhd': (1920, 1080)
            }
            backend = int(self.user.enum_stream_type)

            stream = cv_stream.Stream(
                capture_input=camera_index, backend=backend,
                width=dimensions[dim][0], height=dimensions[dim][1],
            )
        return stream

    def execute(self, context):
        """ Runs movie or stream detection depending on user input. """
        self.user = getattr(context.scene, "cgtinker_mediapipe")
        assert self.user is not None

        # don't activate if modal is running
        if self.user.modal_active is True:
            self.user.modal_active = False
            self.report({'INFO'}, "Stopped detection.")
            return {'FINISHED'}
        else:
            self.user.modal_active = True

        # init stream and chain
        stream = self.get_stream()
        self.node_chain = self.get_chain(stream)
        if self.node_chain is None:
            self.user.modal_active = False
            return {'FINISHED'}

        self.set_pose_constraints_locked(getattr(self.user, "lock_body_motion", False))
        if self.user.enum_detection_type == 'HOLISTIC':
            self.set_hand_orientation_constraints()

        # add a timer property and start running
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.0, window=context.window)
        context.window_manager.modal_handler_add(self)

        # memo skipped frames
        self.memo = []
        self.stream_memo = None
        self.report(
            {'INFO'}, f"Running {self.user.enum_detection_type} as modal.")
        return {'RUNNING_MODAL'}

    @classmethod
    def poll(cls, context):
        return context.mode in {'OBJECT', 'POSE'}

    @staticmethod
    def simple_smoothing(memo, cur):
        """ Expects list with sub-lists containing [int, [float, float, float]].
        Smooths the float part of the sub-lists. """
        def smooth_by_add_divide(x, y):
            for i, *_ in enumerate(zip(x, y)):
                x[i] += y[i]
                x[i] /= 2

        def addable(x, y):
            # check if [int, [float, float float]]
            if not isinstance(x, list) or not isinstance(y, list):
                print("CATCHED NOT LIST ERR")
                return False

            if not len(x) == 2 or not len(y) == 2:
                return False

            if not len(x[1]) == 3 or not len(y[1]) == 3:
                return False

            smooth_by_add_divide(x[1], y[1])
            return True

        def smooth_memo_contents(x, y):
            # checks if addable contents, else splits into sub-arrays
            # and retries. y may get added to x, if x is empty.
            if not isinstance(y, list):
                return
            if not isinstance(x, list):
                x = y
            if len(x) == 0 and len(y) != 0:
                x += y

            for l1, l2 in zip(x, y):
                if not addable(l1, l2):
                    smooth_memo_contents(l1, l2)

        smooth_memo_contents(memo, cur)
        return memo

    @staticmethod
    def _is_numeric_sequence(value):
        return (
            isinstance(value, (list, tuple))
            and len(value) == 3
            and all(isinstance(v, numbers.Number) for v in value)
        )

    @classmethod
    def _smooth_data(cls, previous, current, alpha):
        if current is None or current == []:
            return current
        if previous is None or previous == []:
            return copy.deepcopy(current)

        if cls._is_numeric_sequence(previous) and cls._is_numeric_sequence(current):
            return [
                (1.0 - alpha) * float(old) + alpha * float(new)
                for old, new in zip(previous, current)
            ]

        is_landmark_pair = (
            isinstance(previous, list)
            and isinstance(current, list)
            and len(previous) == 2
            and len(current) == 2
            and isinstance(previous[0], int)
            and isinstance(current[0], int)
            and previous[0] == current[0]
        )
        if is_landmark_pair:
            return [current[0], cls._smooth_data(previous[1], current[1], alpha)]

        if isinstance(previous, list) and isinstance(current, list) and len(previous) == len(current):
            return [
                cls._smooth_data(old, new, alpha)
                for old, new in zip(previous, current)
            ]

        return copy.deepcopy(current)

    def smooth_stream_data(self, data):
        if self.user.enum_detection_type == 'HOLISTIC' and isinstance(data, list) and len(data) == 3:
            previous = self.stream_memo if isinstance(self.stream_memo, list) and len(self.stream_memo) == 3 else [None, None, None]
            pose_alpha = getattr(self.user, "pose_smoothing_alpha", 0.35)
            smoothed = [
                self._smooth_data(previous[0], data[0], 0.75),  # hands should stay responsive
                self._smooth_data(previous[1], data[1], 0.50),
                self._smooth_data(previous[2], data[2], pose_alpha),  # pose needs stronger damping
            ]
        else:
            alpha = {
                'HAND': 0.75,
                'FACE': 0.50,
                'POSE': getattr(self.user, "pose_smoothing_alpha", 0.35),
            }.get(self.user.enum_detection_type, 0.50)
            smoothed = self._smooth_data(self.stream_memo, data, alpha)

        self.stream_memo = copy.deepcopy(smoothed)
        return smoothed

    @staticmethod
    def _pose_driver_names():
        return {
            f"cgt_{driver_name}"
            for driver_name in cgt_defaults.pose.values()
        }

    @classmethod
    def set_pose_constraints_locked(cls, locked):
        pose_driver_names = cls._pose_driver_names()
        for obj in bpy.data.objects:
            if obj.type != 'ARMATURE':
                continue
            for bone in obj.pose.bones:
                for constraint in bone.constraints:
                    target = getattr(constraint, "target", None)
                    if target is None:
                        continue
                    target_name = target.name[:-2] if target.name.endswith(".D") else target.name
                    if target_name in pose_driver_names:
                        constraint.mute = locked

    @staticmethod
    def _constraint_target_name(constraint):
        target = getattr(constraint, "target", None)
        if target is None:
            return None

        return target.name[:-2] if target.name.endswith(".D") else target.name

    @classmethod
    def set_hand_orientation_constraints(cls):
        hand_wrist_targets = {"cgt_wrist.L", "cgt_wrist.R"}
        pose_wrist_targets = {"cgt_left_wrist", "cgt_right_wrist"}

        for obj in bpy.data.objects:
            if obj.type != 'ARMATURE':
                continue

            for bone in obj.pose.bones:
                if bone.name not in {"hand_ik.L", "hand_ik.R"}:
                    continue

                for constraint in bone.constraints:
                    if constraint.type != 'COPY_ROTATION':
                        continue

                    target_name = cls._constraint_target_name(constraint)
                    if target_name in hand_wrist_targets:
                        constraint.mute = False
                        constraint.influence = 1.0
                    elif target_name in pose_wrist_targets:
                        constraint.mute = True
                        constraint.influence = 0.0

    def filter_locked_body_data(self, data):
        if not getattr(self.user, "lock_body_motion", False):
            return data

        if self.user.enum_detection_type == 'HOLISTIC' and isinstance(data, list) and len(data) == 3:
            locked_data = copy.deepcopy(data)
            locked_data[2] = []
            return locked_data

        if self.user.enum_detection_type == 'POSE':
            return []

        return data

    def modal(self, context, event):
        """ Run detection as modal operation, finish with 'Q', 'ESC' or 'RIGHT MOUSE'. """
        assert self.node_chain is not None
        if event.type == "TIMER" and self.user.modal_active:
            if self.user.detection_input_type == 'movie':
                # get data
                data, _frame = self.node_chain.nodes[0].update([], self.frame)
                if data is None:
                    return self.cancel(context)
                data = self.filter_locked_body_data(data)

                # smooth gathered data
                self.simple_smoothing(self.memo, data)
                if self.frame % self.key_step == 0:
                    for node in self.node_chain.nodes[1:]:
                        node.update(self.memo, self.frame)
                    self.memo.clear()

                self.frame += 1
            else:
                data, _ = self.node_chain.nodes[0].update([], self.frame)
                if data is None:
                    return self.cancel(context)
                data = self.filter_locked_body_data(data)
                data = self.smooth_stream_data(data)
                for node in self.node_chain.nodes[1:]:
                    data, _ = node.update(data, self.frame)
                self.frame += self.key_step

        if event.type in {'Q', 'ESC', 'RIGHT_MOUSE'} or self.user.modal_active is False:
            return self.cancel(context)

        return {'PASS_THROUGH'}

    def cancel(self, context):
        """ Upon finishing detection clear the handlers. """
        self.user.modal_active = False  # noqa
        del self.node_chain
        wm = context.window_manager
        if self._timer:
            wm.event_timer_remove(self._timer)
        logging.debug("FINISHED DETECTION")
        return {'FINISHED'}


def register():
    bpy.utils.register_class(WM_CGT_MP_modal_detection_operator)


def unregister():
    bpy.utils.unregister_class(WM_CGT_MP_modal_detection_operator)
