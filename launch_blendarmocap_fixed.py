import sys
import importlib.util

import addon_utils
import bpy


REPO_DIR = "/Users/kiki/Documents/testend"
ADDON_NAME = "BlendArMocap-main"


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

scene = bpy.context.scene
user = getattr(scene, "cgtinker_mediapipe", None)
if user is not None:
    user.detection_input_type = "stream"
    user.enum_detection_type = "HOLISTIC"
    user.webcam_input_device = 0
    user.key_frame_step = 1
    user.enum_stream_dim = "sd"
    user.enum_stream_type = "0"
    user.min_detection_confidence = 0.65
    user.mirror_hands_to_rig = True
    user.lock_body_motion = True
    user.modal_active = False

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
        print(f"BlendArMocap auto start failed: {exc}")
    return None


if not bpy.app.background:
    bpy.app.timers.register(start_detection, first_interval=1.0)

print("Fixed BlendArMocap is enabled with mirrored hand mapping and locked body motion.")
print("Press Q or Esc in Blender to stop detection.")
