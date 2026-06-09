import importlib
import os
import sys
from mathutils import Vector

import bpy


REPO_DIR = "/Users/kiki/Documents/testend"
ADDON_NAME = "BlendArMocap-main"
SOURCE_BLEND = os.path.join(REPO_DIR, "30_mediapipe_fixed_combined.blend")
CHARACTER_BLEND = "/Users/kiki/Downloads/test.blend"
OUTPUT_BLEND = os.path.join(REPO_DIR, "30_mediapipe_fixed_combined_ch23_avatar_smooth.blend")
PREVIEW_PNG = os.path.join(REPO_DIR, "30_mediapipe_fixed_combined_ch23_avatar_smooth_preview.png")

CHARACTER_COLLECTION = "CH23_CHARACTER"
README_TEXT = "CH23_CHARACTER_README"
CHARACTER_ARMATURE_NAME = "Ch23_Armature"
POSE_SMOOTHING_ALPHA = 0.15
MIN_DETECTION_CONFIDENCE = 0.75


BONE_ROTATION_MAP = {
    "mixamorig:Hips": "torso",
    "mixamorig:Spine": "torso",
    "mixamorig:Spine1": "chest",
    "mixamorig:Spine2": "chest",
    "mixamorig:Neck": "neck",
    "mixamorig:Head": "head",
    "mixamorig:LeftShoulder": "DEF-shoulder.L",
    "mixamorig:LeftArm": "DEF-upper_arm.L",
    "mixamorig:LeftForeArm": "DEF-forearm.L",
    "mixamorig:LeftHand": "DEF-hand.L",
    "mixamorig:RightShoulder": "DEF-shoulder.R",
    "mixamorig:RightArm": "DEF-upper_arm.R",
    "mixamorig:RightForeArm": "DEF-forearm.R",
    "mixamorig:RightHand": "DEF-hand.R",
    "mixamorig:LeftUpLeg": "DEF-thigh.L",
    "mixamorig:LeftLeg": "DEF-shin.L",
    "mixamorig:LeftFoot": "DEF-foot.L",
    "mixamorig:LeftToeBase": "DEF-toe.L",
    "mixamorig:RightUpLeg": "DEF-thigh.R",
    "mixamorig:RightLeg": "DEF-shin.R",
    "mixamorig:RightFoot": "DEF-foot.R",
    "mixamorig:RightToeBase": "DEF-toe.R",
}


RETARGET_INFLUENCES = {
    "mixamorig:Hips": 0.22,
    "mixamorig:Spine": 0.25,
    "mixamorig:Spine1": 0.30,
    "mixamorig:Spine2": 0.30,
    "mixamorig:Neck": 0.45,
    "mixamorig:Head": 0.45,
    "mixamorig:LeftShoulder": 0.65,
    "mixamorig:RightShoulder": 0.65,
    "mixamorig:LeftUpLeg": 0.35,
    "mixamorig:LeftLeg": 0.35,
    "mixamorig:LeftFoot": 0.40,
    "mixamorig:LeftToeBase": 0.40,
    "mixamorig:RightUpLeg": 0.35,
    "mixamorig:RightLeg": 0.35,
    "mixamorig:RightFoot": 0.40,
    "mixamorig:RightToeBase": 0.40,
}

HIPS_LOCATION_INFLUENCE = 0.20


FINGER_MAP = {
    "Thumb": "thumb",
    "Index": "f_index",
    "Middle": "f_middle",
    "Ring": "f_ring",
    "Pinky": "f_pinky",
}


def add_finger_maps():
    for side_name, side_suffix in (("Left", ".L"), ("Right", ".R")):
        for mixamo_name, rig_name in FINGER_MAP.items():
            for index in range(1, 4):
                BONE_ROTATION_MAP[
                    f"mixamorig:{side_name}Hand{mixamo_name}{index}"
                ] = f"DEF-{rig_name}.{index:02d}{side_suffix}"


add_finger_maps()


def ensure_source_loaded():
    current = os.path.abspath(bpy.data.filepath) if bpy.data.filepath else ""
    if current != os.path.abspath(SOURCE_BLEND):
        bpy.ops.wm.open_mainfile(filepath=SOURCE_BLEND)


def remove_collection(name):
    collection = bpy.data.collections.get(name)
    if collection is None:
        return

    for child in list(collection.children):
        remove_collection(child.name)

    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    bpy.data.collections.remove(collection)


def make_collection(name):
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def link_to_collection(obj, collection):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    collection.objects.link(obj)


def append_character_objects():
    with bpy.data.libraries.load(CHARACTER_BLEND, link=False) as (data_from, data_to):
        object_names = [
            name
            for name in data_from.objects
            if name == "Armature" or name.startswith("Ch23_")
        ]
        data_to.objects = object_names

    loaded = [obj for obj in data_to.objects if obj is not None]
    armatures = [obj for obj in loaded if obj.type == "ARMATURE"]
    if len(armatures) != 1:
        raise RuntimeError(f"Expected one Ch23 armature, found {len(armatures)}")

    meshes = [obj for obj in loaded if obj.type == "MESH" and obj.name.startswith("Ch23_")]
    if len(meshes) != 8:
        raise RuntimeError(f"Expected eight Ch23 meshes, found {len(meshes)}")

    return armatures[0], meshes


def bounds_for_objects(objects):
    bpy.context.view_layer.update()
    points = [
        obj.matrix_world @ Vector(corner)
        for obj in objects
        for corner in obj.bound_box
    ]
    mins = Vector((min(point[i] for point in points) for i in range(3)))
    maxs = Vector((max(point[i] for point in points) for i in range(3)))
    return mins, maxs


def rig_def_bounds(rig):
    points = []
    for bone in rig.pose.bones:
        if bone.name.startswith("DEF-"):
            points.extend([rig.matrix_world @ bone.head, rig.matrix_world @ bone.tail])

    mins = Vector((min(point[i] for point in points) for i in range(3)))
    maxs = Vector((max(point[i] for point in points) for i in range(3)))
    return mins, maxs


def rename_and_prepare_character(armature, meshes, collection):
    armature.name = CHARACTER_ARMATURE_NAME
    armature.data.name = f"{CHARACTER_ARMATURE_NAME}_data"
    armature.animation_data_clear()
    armature.show_in_front = False
    armature.display_type = "WIRE"
    armature.data.display_type = "WIRE"

    link_to_collection(armature, collection)

    for mesh in meshes:
        mesh.animation_data_clear()
        mesh.hide_render = False
        mesh.hide_viewport = False
        link_to_collection(mesh, collection)
        for modifier in mesh.modifiers:
            if modifier.type == "ARMATURE":
                modifier.object = armature


def align_character_to_rig(armature, meshes, rig):
    rig_min, rig_max = rig_def_bounds(rig)
    character_min, character_max = bounds_for_objects(meshes)
    rig_height = rig_max.z - rig_min.z
    character_height = character_max.z - character_min.z

    if character_height <= 0.0:
        raise RuntimeError("Ch23 character height is zero; cannot align")

    scale_factor = rig_height / character_height
    armature.scale = tuple(component * scale_factor for component in armature.scale)
    bpy.context.view_layer.update()

    character_min, character_max = bounds_for_objects(meshes)
    rig_center = (rig_min + rig_max) * 0.5
    character_center = (character_min + character_max) * 0.5
    delta = Vector((
        rig_center.x - character_center.x,
        rig_center.y - character_center.y,
        rig_min.z - character_min.z,
    ))
    armature.location += delta
    bpy.context.view_layer.update()

    print(
        "Aligned Ch23 character:",
        f"scale_factor={scale_factor:.5f}",
        f"delta=({delta.x:.4f}, {delta.y:.4f}, {delta.z:.4f})",
    )


def add_copy_rotation_constraint(pose_bone, rig, target_bone_name):
    constraint = pose_bone.constraints.new(type="COPY_ROTATION")
    constraint.name = f"Retarget rotation from {target_bone_name}"
    constraint.target = rig
    constraint.subtarget = target_bone_name
    constraint.target_space = "LOCAL"
    constraint.owner_space = "LOCAL"
    constraint.mix_mode = "REPLACE"
    constraint.influence = RETARGET_INFLUENCES.get(pose_bone.name, 1.0)
    return constraint


def add_hips_location_constraint(pose_bone, rig):
    constraint = pose_bone.constraints.new(type="COPY_LOCATION")
    constraint.name = "Retarget hips location from rig"
    constraint.target = rig
    constraint.subtarget = "hips"
    constraint.target_space = "LOCAL"
    constraint.owner_space = "LOCAL"
    constraint.influence = HIPS_LOCATION_INFLUENCE
    return constraint


def add_retarget_constraints(armature, rig):
    missing = []

    for source_bone_name, target_bone_name in BONE_ROTATION_MAP.items():
        source_bone = armature.pose.bones.get(source_bone_name)
        target_bone = rig.pose.bones.get(target_bone_name)

        if source_bone is None or target_bone is None:
            missing.append((source_bone_name, target_bone_name))
            continue

        source_bone.rotation_mode = "XYZ"
        add_copy_rotation_constraint(source_bone, rig, target_bone_name)

    hips = armature.pose.bones.get("mixamorig:Hips")
    if hips is not None and rig.pose.bones.get("hips") is not None:
        add_hips_location_constraint(hips, rig)

    if missing:
        print("Skipped missing retarget bones:", missing)


def tidy_original_controls():
    for obj in bpy.data.objects:
        if obj.name.startswith("WGT-rig_"):
            obj.display_type = "WIRE"
            obj.hide_render = True
        elif obj.name.startswith("cgt_"):
            obj.hide_render = True
        elif obj.name in {"metarig", "rig"}:
            obj.display_type = "WIRE"
            obj.hide_render = True
            if obj.type == "ARMATURE":
                obj.data.display_type = "WIRE"
                obj.data.show_names = False
                obj.data.show_axes = False
        elif obj.name.startswith("avatar_"):
            obj.hide_viewport = True
            obj.hide_render = True

    for collection_name in ("AVATAR_SHELL", "AVATAR_HELPERS"):
        collection = bpy.data.collections.get(collection_name)
        if collection is not None:
            collection.hide_viewport = True
            collection.hide_render = True


def add_readme():
    text = bpy.data.texts.get(README_TEXT) or bpy.data.texts.new(README_TEXT)
    text.clear()
    text.write(
        "Ch23 character full body smoothing retarget pass\n"
        "\n"
        "This file appends the packed Ch23 Mixamo character from "
        "/Users/kiki/Downloads/test.blend into the stable MediaPipe combined "
        "tracking scene. The original Ch23 mesh, materials, packed textures, "
        "Mixamo armature, and skin weights are preserved. The Ch23 armature "
        "is driven by a quick Mixamo-to-Rigify constraint bridge with reduced "
        "torso, hip, leg, neck, and head influence. Arms, hands, and fingers "
        "remain responsive. This is a full body smoothing version, not a "
        "body-lock version or a final Rigify re-skin.\n"
        "\n"
        "Generated collection: CH23_CHARACTER. Main armature: Ch23_Armature. "
        "Use launch_blendarmocap_ch23_smooth.py with this blend for live "
        "webcam tracking. Defaults: lock_body_motion=False, "
        f"min_detection_confidence={MIN_DETECTION_CONFIDENCE}, "
        f"pose_smoothing_alpha={POSE_SMOOTHING_ALPHA}.\n"
    )


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_camera_and_light(meshes):
    for name in ("ch23_preview_camera", "ch23_key_light"):
        obj = bpy.data.objects.get(name)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)

    bounds_min, bounds_max = bounds_for_objects(meshes)
    center = (bounds_min + bounds_max) * 0.5
    height = bounds_max.z - bounds_min.z

    bpy.ops.object.light_add(type="AREA", location=(center.x, center.y - 2.4, bounds_max.z + 0.8))
    light = bpy.context.object
    light.name = "ch23_key_light"
    light.data.name = "ch23_key_light_data"
    light.data.energy = 650.0
    light.data.size = 4.5

    bpy.ops.object.camera_add(location=(center.x, center.y - 3.15, bounds_min.z + height * 0.58))
    camera = bpy.context.object
    camera.name = "ch23_preview_camera"
    camera.data.name = "ch23_preview_camera_data"
    camera.data.lens = 45
    look_at(camera, (center.x, center.y, bounds_min.z + height * 0.58))
    bpy.context.scene.camera = camera

    collection = bpy.data.collections.get(CHARACTER_COLLECTION)
    if collection is not None:
        link_to_collection(light, collection)
        link_to_collection(camera, collection)


def configure_scene():
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 1400
    scene.world.color = (0.78, 0.82, 0.88)

    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        pass

    if hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = 64

    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0


def set_ch23_smooth_scene_settings():
    scene = bpy.context.scene
    settings = getattr(scene, "cgtinker_mediapipe", None)
    if settings is not None:
        settings.detection_input_type = "stream"
        settings.enum_detection_type = "HOLISTIC"
        settings.webcam_input_device = 0
        settings.key_frame_step = 1
        settings.enum_stream_dim = "sd"
        settings.enum_stream_type = "0"
        settings.min_detection_confidence = MIN_DETECTION_CONFIDENCE
        settings.pose_smoothing_alpha = POSE_SMOOTHING_ALPHA
        settings.mirror_hands_to_rig = True
        settings.lock_body_motion = False
        settings.modal_active = False

    if REPO_DIR not in sys.path:
        sys.path.insert(0, REPO_DIR)

    try:
        cgt_mp_registration = importlib.import_module(
            f"{ADDON_NAME}.src.cgt_mediapipe.cgt_mp_registration"
        )
        cgt_mp_registration.set_scene_overrides(
            scene,
            detection_input_type="stream",
            enum_detection_type="HOLISTIC",
            webcam_input_device=0,
            key_frame_step=1,
            enum_stream_dim="sd",
            enum_stream_type="0",
            min_detection_confidence=MIN_DETECTION_CONFIDENCE,
            pose_smoothing_alpha=POSE_SMOOTHING_ALPHA,
            mirror_hands_to_rig=True,
            lock_body_motion=False,
        )
    except Exception as exc:
        print(f"Unable to write MediaPipe scene overrides: {exc}")


def verify_retarget_constraints(armature, rig):
    missing = []
    for pose_bone in armature.pose.bones:
        for constraint in pose_bone.constraints:
            target = getattr(constraint, "target", None)
            if target is None:
                missing.append((pose_bone.name, constraint.name, "missing target"))
                continue

            subtarget = getattr(constraint, "subtarget", "")
            if target == rig and subtarget and rig.pose.bones.get(subtarget) is None:
                missing.append((pose_bone.name, constraint.name, f"missing subtarget {subtarget}"))

    if missing:
        raise RuntimeError(f"Missing retarget constraint targets: {missing}")


def save_and_render():
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND)
    bpy.context.scene.render.filepath = PREVIEW_PNG
    bpy.ops.render.render(write_still=True)
    print(f"Saved Ch23 avatar blend: {OUTPUT_BLEND}")
    print(f"Saved Ch23 preview: {PREVIEW_PNG}")


def main():
    ensure_source_loaded()
    remove_collection(CHARACTER_COLLECTION)

    collection = make_collection(CHARACTER_COLLECTION)
    rig = bpy.data.objects.get("rig")
    if rig is None:
        raise RuntimeError("Missing target Rigify object named 'rig'")

    armature, meshes = append_character_objects()
    rename_and_prepare_character(armature, meshes, collection)
    align_character_to_rig(armature, meshes, rig)
    add_retarget_constraints(armature, rig)
    verify_retarget_constraints(armature, rig)
    tidy_original_controls()
    add_readme()
    setup_camera_and_light(meshes)
    configure_scene()
    set_ch23_smooth_scene_settings()

    bpy.context.view_layer.update()
    save_and_render()


if __name__ == "__main__":
    main()
