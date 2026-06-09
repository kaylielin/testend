import logging
import bpy
from ..cgt_core.cgt_utils import cgt_user_prefs
from . import cgt_mp_interface, cgt_mp_preferences, cgt_mp_detection_operator, cgt_mp_properties


classes = [
    cgt_mp_properties,
    cgt_mp_detection_operator,
    cgt_mp_interface,
    cgt_mp_preferences
]

MP_ATTRS = {
    "local_user": False,
    "key_frame_step": 4,
    "webcam_input_device": 0,
    "detection_input_type": "movie",
    "enum_detection_type": "HAND",
    "enum_stream_dim": "sd",
    "enum_stream_type": "0",
    "min_detection_confidence": 0.5,
    "pose_smoothing_alpha": 0.35,
    "hand_model_complexity": 1,
    "pose_model_complexity": 1,
    "holistic_model_complexity": 1,
    "refine_face_landmarks": False,
    "mirror_hands_to_rig": True,
    "lock_body_motion": False
}

SCENE_OVERRIDE_ENABLED = "cgt_mediapipe_override_enabled"
SCENE_OVERRIDE_PREFIX = "cgt_mediapipe_override_"


def set_scene_overrides(scene, **overrides):
    scene[SCENE_OVERRIDE_ENABLED] = True
    for property_name, value in overrides.items():
        if property_name not in MP_ATTRS:
            logging.warning(f"{property_name} - not a MediaPipe preference.")
            continue
        scene[f"{SCENE_OVERRIDE_PREFIX}{property_name}"] = value


def get_scene_overrides(scene):
    if not scene.get(SCENE_OVERRIDE_ENABLED, False):
        return {}

    overrides = {}
    for property_name in MP_ATTRS:
        override_key = f"{SCENE_OVERRIDE_PREFIX}{property_name}"
        if override_key in scene:
            overrides[property_name] = scene[override_key]
    return overrides


def apply_scene_overrides(scene, user):
    for property_name, value in get_scene_overrides(scene).items():
        if not hasattr(user, property_name):
            logging.warning(f"{property_name} - not available.")
            continue
        setattr(user, property_name, value)


@bpy.app.handlers.persistent
def save_preferences(*args):
    scene = bpy.context.scene
    user = scene.cgtinker_mediapipe  # noqa
    preferences = {attr: getattr(user, attr, default) for attr, default in MP_ATTRS.items()}
    scene_overrides = get_scene_overrides(scene)
    if scene_overrides:
        stored_preferences = cgt_user_prefs.get_prefs(**MP_ATTRS)
        for property_name in scene_overrides:
            preferences[property_name] = stored_preferences.get(property_name, MP_ATTRS[property_name])
    cgt_user_prefs.set_prefs(**preferences)


@bpy.app.handlers.persistent
def load_preferences(*args):
    stored_preferences = cgt_user_prefs.get_prefs(**MP_ATTRS)
    scene = bpy.context.scene
    user = scene.cgtinker_mediapipe # noqa
    for property_name, value in stored_preferences.items():
        if not hasattr(user, property_name):
            logging.warning(f"{property_name} - not available.")
        setattr(user, property_name, value)
    apply_scene_overrides(scene, user)


def register():
    for cls in classes:
        if cls is None:
            continue
        cls.register()

    bpy.app.handlers.save_pre.append(save_preferences)
    bpy.app.handlers.load_post.append(load_preferences)


def unregister():
    for cls in reversed(classes):
        if cls is None:
            continue
        cls.unregister()
