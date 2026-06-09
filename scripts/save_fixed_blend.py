import importlib
import sys

import addon_utils
import bpy


REPO_DIR = "/Users/kiki/Documents/testend"
ADDON_NAME = "BlendArMocap-main"
OUTPUT_BLEND = "/Users/kiki/Documents/testend/30_mediapipe_fixed_v2.blend"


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
POSE_DRIVER_NAMES = {
    f"cgt_{driver_name}"
    for driver_name in cgt_naming.cgt_defaults.pose.values()
}
HAND_DRIVER_NAMES = {
    f"cgt_{driver_name}{suffix}"
    for driver_name in cgt_naming.cgt_defaults.hand.values()
    for suffix in (".L", ".R")
}


def set_pose_constraints_locked(locked=True):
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
    settings.lock_body_motion = True
    settings.modal_active = False

rig = bpy.data.objects.get("rig")
if rig is not None:
    rig["mediapipe_fix"] = (
        "Use launch_blendarmocap_fixed.py from this project so Blender loads "
        "the patched local BlendArMocap code."
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig

clear_mediapipe_source_animation()
set_pose_constraints_locked(True)

note = bpy.data.texts.get("MEDIAPIPE_FIX_README") or bpy.data.texts.new("MEDIAPIPE_FIX_README")
note.clear()
note.write(
    "MediaPipe fix project v2\n"
    "\n"
    "Open this blend through launch_blendarmocap_fixed.py. The local add-on "
    "mirrors MediaPipe hand sides to the same visible side as the Rigify pose "
    "mapping, so single-hand signing no longer jumps to the wrong hand.\n"
    "\n"
    "Body motion is locked by default: pose landmarks are ignored and pose "
    "retarget constraints are muted, while hand/finger controls remain live. "
    "This prevents noisy pose estimates from pulling the whole skeleton around.\n"
    "\n"
    "Default mode is HOLISTIC, key_frame_step=1, confidence=0.65, "
    "mirror_hands_to_rig=True, lock_body_motion=True.\n"
)

bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND)
print(f"Saved fixed blend: {OUTPUT_BLEND}")
