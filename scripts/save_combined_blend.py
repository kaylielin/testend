import importlib
import sys

import addon_utils
import bpy


REPO_DIR = "/Users/kiki/Documents/testend"
ADDON_NAME = "BlendArMocap-main"
OUTPUT_BLEND = "/Users/kiki/Documents/testend/30_mediapipe_fixed_combined.blend"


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

cgt_naming = importlib.import_module(f"{ADDON_NAME}.src.cgt_core.cgt_naming")
cgt_user_prefs = importlib.import_module(f"{ADDON_NAME}.src.cgt_core.cgt_utils.cgt_user_prefs")
cgt_mp_registration = importlib.import_module(f"{ADDON_NAME}.src.cgt_mediapipe.cgt_mp_registration")
ORIGINAL_PREFERENCES = cgt_user_prefs.get_prefs(**cgt_mp_registration.MP_ATTRS)
POSE_DRIVER_NAMES = {
    f"cgt_{driver_name}"
    for driver_name in cgt_naming.cgt_defaults.pose.values()
}
HAND_DRIVER_NAMES = {
    f"cgt_{driver_name}{suffix}"
    for driver_name in cgt_naming.cgt_defaults.hand.values()
    for suffix in (".L", ".R")
}
HAND_WRIST_DRIVER_NAMES = {"cgt_wrist.L", "cgt_wrist.R"}
POSE_WRIST_DRIVER_NAMES = {"cgt_left_wrist", "cgt_right_wrist"}


def set_pose_constraints_locked(locked=False):
    for obj in bpy.data.objects:
        if obj.type != "ARMATURE":
            continue
        for bone in obj.pose.bones:
            for constraint in bone.constraints:
                target = getattr(constraint, "target", None)
                if target is None:
                    continue
                target_name = target.name[:-2] if target.name.endswith(".D") else target.name
                if target_name in POSE_DRIVER_NAMES:
                    constraint.mute = locked


def set_hand_orientation_constraints():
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
                if target_name in HAND_WRIST_DRIVER_NAMES:
                    constraint.mute = False
                    constraint.influence = 1.0
                elif target_name in POSE_WRIST_DRIVER_NAMES:
                    constraint.mute = True
                    constraint.influence = 0.0


def clear_mediapipe_source_animation():
    for obj in bpy.data.objects:
        if obj.get("cgt_id") is None:
            continue
        obj.animation_data_clear()
        if obj.name in HAND_DRIVER_NAMES:
            obj.location = (0.0, 0.0, 0.0)
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            obj.scale = (1.0, 1.0, 1.0)

    for action in list(bpy.data.actions):
        if action.name.startswith("cgt_") or action.name in {"headAction", "chinAction"}:
            bpy.data.actions.remove(action, do_unlink=True)


scene = bpy.context.scene
settings = getattr(scene, "cgtinker_mediapipe", None)
if settings is not None:
    settings.detection_input_type = "stream"
    settings.enum_detection_type = "HOLISTIC"
    settings.webcam_input_device = 0
    settings.key_frame_step = 1
    settings.enum_stream_dim = "sd"
    settings.enum_stream_type = "0"
    settings.min_detection_confidence = 0.65
    settings.mirror_hands_to_rig = True
    settings.lock_body_motion = False
    settings.modal_active = False
    cgt_mp_registration.set_scene_overrides(
        scene,
        detection_input_type=settings.detection_input_type,
        enum_detection_type=settings.enum_detection_type,
        mirror_hands_to_rig=settings.mirror_hands_to_rig,
        lock_body_motion=settings.lock_body_motion,
    )

rig = bpy.data.objects.get("rig")
if rig is not None:
    rig["mediapipe_fix"] = (
        "Use launch_blendarmocap_combined.py from this project for stable "
        "hands plus live body/arm motion."
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig

clear_mediapipe_source_animation()
set_pose_constraints_locked(False)
set_hand_orientation_constraints()

note = bpy.data.texts.get("MEDIAPIPE_FIX_README") or bpy.data.texts.new("MEDIAPIPE_FIX_README")
note.clear()
note.write(
    "MediaPipe fix project combined\n"
    "\n"
    "This file can be opened directly, or through "
    "launch_blendarmocap_combined.py. It keeps the v2 stable hand assignment "
    "and mirrored hand mapping, while allowing Holistic pose landmarks to "
    "drive the body and arm retarget constraints. Hand palm orientation comes "
    "from the hand landmarks, so pose-wrist rotation is disabled on hand_ik "
    "while pose-wrist location stays live.\n"
    "\n"
    "This file intentionally does not import old cgt_*Action keyframes from "
    "30_mediapipe_fixed.blend. It is meant for live webcam tracking with a "
    "clean MediaPipe source state.\n"
    "\n"
    "Default mode is HOLISTIC, key_frame_step=1, confidence=0.65, "
    "mirror_hands_to_rig=True, lock_body_motion=False. These values are "
    "stored as scene-level overrides so global add-on preferences cannot "
    "turn body motion back off when this blend is opened directly.\n"
)

bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND)
cgt_user_prefs.set_prefs(**ORIGINAL_PREFERENCES)
print(f"Saved combined blend: {OUTPUT_BLEND}")
