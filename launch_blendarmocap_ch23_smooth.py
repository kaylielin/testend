import importlib
import importlib.util
import sys

import addon_utils
import bpy


REPO_DIR = "/Users/kiki/Documents/testend"
ADDON_NAME = "BlendArMocap-main"
POSE_SMOOTHING_ALPHA = 0.15
MIN_DETECTION_CONFIDENCE = 0.75


if REPO_DIR not in sys.path:
    sys.path.insert(0, REPO_DIR)

try:
    addon_utils.disable(ADDON_NAME, default_set=False)
except Exception:
    pass

for name in list(sys.modules):
    if name == ADDON_NAME or name.startswith(f"{ADDON_NAME}."):
        del sys.modules[name]

addon_utils.enable(ADDON_NAME, default_set=True, persistent=True)

spec = importlib.util.find_spec(ADDON_NAME)
if spec is not None:
    print(f"BlendArMocap loaded from: {spec.origin}")

cgt_mp_registration = importlib.import_module(
    f"{ADDON_NAME}.src.cgt_mediapipe.cgt_mp_registration"
)

scene = bpy.context.scene
user = getattr(scene, "cgtinker_mediapipe", None)
if user is not None:
    user.detection_input_type = "stream"
    user.enum_detection_type = "HOLISTIC"
    user.webcam_input_device = 0
    user.key_frame_step = 1
    user.enum_stream_dim = "sd"
    user.enum_stream_type = "0"
    user.min_detection_confidence = MIN_DETECTION_CONFIDENCE
    user.pose_smoothing_alpha = POSE_SMOOTHING_ALPHA
    user.mirror_hands_to_rig = True
    user.lock_body_motion = False
    user.modal_active = False
    cgt_mp_registration.set_scene_overrides(
        scene,
        detection_input_type=user.detection_input_type,
        enum_detection_type=user.enum_detection_type,
        webcam_input_device=user.webcam_input_device,
        key_frame_step=user.key_frame_step,
        enum_stream_dim=user.enum_stream_dim,
        enum_stream_type=user.enum_stream_type,
        min_detection_confidence=user.min_detection_confidence,
        pose_smoothing_alpha=user.pose_smoothing_alpha,
        mirror_hands_to_rig=user.mirror_hands_to_rig,
        lock_body_motion=user.lock_body_motion,
    )


def set_hand_orientation_constraints():
    hand_wrist_targets = {"cgt_wrist.L", "cgt_wrist.R"}
    pose_wrist_targets = {"cgt_left_wrist", "cgt_right_wrist"}

    for obj in bpy.data.objects:
        if obj.type != "ARMATURE":
            continue

        for bone in obj.pose.bones:
            if bone.name not in {"hand_ik.L", "hand_ik.R"}:
                continue

            for constraint in bone.constraints:
                if constraint.type != "COPY_ROTATION":
                    continue

                target = getattr(constraint, "target", None)
                if target is None:
                    continue

                target_name = target.name[:-2] if target.name.endswith(".D") else target.name
                if target_name in hand_wrist_targets:
                    constraint.mute = False
                    constraint.influence = 1.0
                elif target_name in pose_wrist_targets:
                    constraint.mute = True
                    constraint.influence = 0.0


set_hand_orientation_constraints()

rig = bpy.data.objects.get("rig")
if rig is not None:
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig


def start_detection():
    user = getattr(bpy.context.scene, "cgtinker_mediapipe", None)
    if user is None or user.modal_active:
        return None

    try:
        bpy.ops.wm.cgt_feature_detection_operator()
    except Exception as exc:
        print(f"BlendArMocap Ch23 smooth auto start failed: {exc}")
    return None


if not bpy.app.background:
    bpy.app.timers.register(start_detection, first_interval=1.0)

print("Ch23 smooth BlendArMocap is enabled with full body smoothing.")
print("Press Q or Esc in Blender to stop detection.")
