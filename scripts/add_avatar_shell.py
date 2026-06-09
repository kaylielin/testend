import math
import os
from mathutils import Vector

import bpy


REPO_DIR = "/Users/kiki/Documents/testend"
SOURCE_BLEND = os.path.join(REPO_DIR, "30_mediapipe_fixed_combined.blend")
OUTPUT_BLEND = os.path.join(REPO_DIR, "30_mediapipe_fixed_combined_avatar_v1.blend")
PREVIEW_PNG = os.path.join(REPO_DIR, "30_mediapipe_fixed_combined_avatar_v1_preview.png")

SHELL_COLLECTION = "AVATAR_SHELL"
HELPER_COLLECTION = "AVATAR_HELPERS"
README_TEXT = "AVATAR_SHELL_README"


def ensure_source_loaded():
    current = bpy.data.filepath
    if not current:
        bpy.ops.wm.open_mainfile(filepath=SOURCE_BLEND)
        return

    if os.path.abspath(current) == os.path.abspath(OUTPUT_BLEND):
        return

    if os.path.abspath(current) != os.path.abspath(SOURCE_BLEND):
        print(f"Using already-open blend: {current}")


def remove_collection(name):
    collection = bpy.data.collections.get(name)
    if collection is None:
        return

    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    for child in list(collection.children):
        remove_collection(child.name)

    bpy.data.collections.remove(collection)


def make_collection(name, parent=None):
    collection = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(collection)
    else:
        parent.children.link(collection)
    return collection


def link_to_collection(obj, collection):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    collection.objects.link(obj)


def make_material(name, color, roughness=0.55):
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return material


def target_object(name, prefer_deformed=True):
    if prefer_deformed:
        deformed = bpy.data.objects.get(f"{name}.D")
        if deformed is not None:
            return deformed
    return bpy.data.objects.get(name)


def world_location(obj):
    return obj.matrix_world.translation.copy()


def add_copy_location(obj, target, name="Follow location"):
    constraint = obj.constraints.new(type="COPY_LOCATION")
    constraint.name = name
    constraint.target = target
    constraint.target_space = "WORLD"
    constraint.owner_space = "WORLD"
    return constraint


def add_copy_rotation(obj, target, subtarget="", name="Follow rotation"):
    constraint = obj.constraints.new(type="COPY_ROTATION")
    constraint.name = name
    constraint.target = target
    if subtarget:
        constraint.subtarget = subtarget
    constraint.target_space = "WORLD"
    constraint.owner_space = "WORLD"
    return constraint


def add_bone_copy_location(obj, rig, bone_name, head_tail, name="Follow bone point"):
    constraint = obj.constraints.new(type="COPY_LOCATION")
    constraint.name = name
    constraint.target = rig
    constraint.subtarget = bone_name
    constraint.target_space = "WORLD"
    constraint.owner_space = "WORLD"
    if hasattr(constraint, "head_tail"):
        constraint.head_tail = head_tail
    return constraint


def add_driver_average(helper, axis, left, right):
    driver = helper.driver_add("location", axis).driver
    driver.type = "SCRIPTED"
    driver.expression = "(left + right) / 2"

    left_var = driver.variables.new()
    left_var.name = "left"
    left_var.type = "TRANSFORMS"
    left_var.targets[0].id = left
    left_var.targets[0].transform_type = ("LOC_X", "LOC_Y", "LOC_Z")[axis]
    left_var.targets[0].transform_space = "WORLD_SPACE"

    right_var = driver.variables.new()
    right_var.name = "right"
    right_var.type = "TRANSFORMS"
    right_var.targets[0].id = right
    right_var.targets[0].transform_type = ("LOC_X", "LOC_Y", "LOC_Z")[axis]
    right_var.targets[0].transform_space = "WORLD_SPACE"


def make_empty(name, location, collection, display_size=0.04):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = display_size
    obj.location = location
    collection.objects.link(obj)
    return obj


def make_midpoint_helper(name, left, right, collection):
    location = (world_location(left) + world_location(right)) * 0.5
    helper = make_empty(name, location, collection)
    for axis in range(3):
        add_driver_average(helper, axis, left, right)
    return helper


def make_object_location_helper(name, target, collection):
    helper = make_empty(name, world_location(target), collection)
    add_copy_location(helper, target)
    return helper


def make_bone_point_helper(name, rig, bone_name, head_tail, collection):
    pose_bone = rig.pose.bones.get(bone_name)
    if pose_bone is None:
        raise ValueError(f"Missing rig bone: {bone_name}")

    point = pose_bone.head.lerp(pose_bone.tail, head_tail)
    helper = make_empty(name, rig.matrix_world @ point, collection)
    add_bone_copy_location(helper, rig, bone_name, head_tail)
    return helper


def make_cylinder_mesh(name, length, radius, segments=16):
    vertices = []
    faces = []

    for y in (0.0, length):
        for index in range(segments):
            angle = (math.tau * index) / segments
            vertices.append((math.cos(angle) * radius, y, math.sin(angle) * radius))

    bottom_center = len(vertices)
    vertices.append((0.0, 0.0, 0.0))
    top_center = len(vertices)
    vertices.append((0.0, length, 0.0))

    for index in range(segments):
        next_index = (index + 1) % segments
        faces.append((index, next_index, segments + next_index, segments + index))
        faces.append((bottom_center, next_index, index))
        faces.append((top_center, segments + index, segments + next_index))

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return mesh


def align_y_to_vector(obj, direction):
    if direction.length <= 0.0001:
        return
    obj.rotation_euler = direction.to_track_quat("Y", "Z").to_euler()


def make_segment(name, start, end, radius, material, collection, segments=16):
    start_location = world_location(start)
    end_location = world_location(end)
    length = max((end_location - start_location).length, 0.001)

    mesh = make_cylinder_mesh(f"{name}_mesh", length, radius, segments=segments)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = start_location
    align_y_to_vector(obj, end_location - start_location)
    obj.data.materials.append(material)
    collection.objects.link(obj)

    add_copy_location(obj, start)

    track = obj.constraints.new(type="DAMPED_TRACK")
    track.name = "Aim at end"
    track.target = end
    track.track_axis = "TRACK_Y"

    stretch = obj.constraints.new(type="STRETCH_TO")
    stretch.name = "Stretch to end"
    stretch.target = end
    stretch.rest_length = length
    stretch.keep_axis = "SWING_Y"
    stretch.volume = "NO_VOLUME"

    return obj


def make_sphere(name, target, radius, material, collection, scale=(1.0, 1.0, 1.0)):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=24,
        ring_count=12,
        radius=radius,
        location=world_location(target),
    )
    obj = bpy.context.object
    obj.name = name
    obj.data.name = f"{name}_mesh"
    obj.scale = scale
    obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    link_to_collection(obj, collection)
    add_copy_location(obj, target)
    return obj


def make_bone_segment(name, rig, bone_name, radius, material, shell_collection, helper_collection):
    start = make_bone_point_helper(f"{name}_start", rig, bone_name, 0.0, helper_collection)
    end = make_bone_point_helper(f"{name}_end", rig, bone_name, 1.0, helper_collection)
    return make_segment(name, start, end, radius, material, shell_collection)


def make_bone_sphere(name, rig, bone_name, head_tail, radius, material, shell_collection, helper_collection, scale=(1.0, 1.0, 1.0)):
    target = make_bone_point_helper(f"{name}_target", rig, bone_name, head_tail, helper_collection)
    return make_sphere(name, target, radius, material, shell_collection, scale=scale)


def add_head_features(head_obj, eye_material, mouth_material, shell_collection):
    feature_specs = [
        ("avatar_eye.L", (-0.045, -0.165, 0.045), 0.022, eye_material, (1.0, 0.38, 0.65)),
        ("avatar_eye.R", (0.045, -0.165, 0.045), 0.022, eye_material, (1.0, 0.38, 0.65)),
        ("avatar_mouth", (0.0, -0.172, -0.035), 0.018, mouth_material, (2.4, 0.32, 0.55)),
    ]

    for name, local_location, radius, material, scale in feature_specs:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=radius)
        feature = bpy.context.object
        feature.name = name
        feature.data.name = f"{name}_mesh"
        feature.parent = head_obj
        feature.location = local_location
        feature.scale = scale
        feature.data.materials.append(material)
        for poly in feature.data.polygons:
            poly.use_smooth = True
        link_to_collection(feature, shell_collection)


def required_cgt_targets():
    names = [
        "cgt_left_shoulder",
        "cgt_right_shoulder",
        "cgt_left_elbow",
        "cgt_right_elbow",
        "cgt_left_wrist",
        "cgt_right_wrist",
        "cgt_left_hip",
        "cgt_right_hip",
        "cgt_left_knee",
        "cgt_right_knee",
        "cgt_left_ankle",
        "cgt_right_ankle",
        "cgt_left_foot_index",
        "cgt_right_foot_index",
    ]
    targets = {}
    missing = []
    for name in names:
        obj = target_object(name)
        if obj is None:
            missing.append(name)
        else:
            targets[name] = obj
    if missing:
        raise ValueError(f"Missing required MediaPipe targets: {', '.join(missing)}")
    return targets


def build_avatar(shell_collection, helper_collection):
    rig = bpy.data.objects.get("rig")
    if rig is None:
        raise ValueError("Missing rig armature")

    materials = {
        "skin": make_material("Avatar Skin", (0.93, 0.68, 0.48, 1.0)),
        "shirt": make_material("Avatar Shirt", (0.12, 0.38, 0.72, 1.0)),
        "pants": make_material("Avatar Pants", (0.08, 0.12, 0.18, 1.0)),
        "shoe": make_material("Avatar Shoes", (0.02, 0.025, 0.03, 1.0)),
        "eye": make_material("Avatar Eyes", (0.02, 0.02, 0.018, 1.0)),
        "mouth": make_material("Avatar Mouth", (0.42, 0.07, 0.08, 1.0)),
        "joint": make_material("Avatar Soft Joints", (0.18, 0.46, 0.82, 1.0)),
    }

    cgt = required_cgt_targets()
    shoulder_mid = make_midpoint_helper("avatar_shoulder_mid_target", cgt["cgt_left_shoulder"], cgt["cgt_right_shoulder"], helper_collection)
    hip_mid = make_midpoint_helper("avatar_hip_mid_target", cgt["cgt_left_hip"], cgt["cgt_right_hip"], helper_collection)

    make_segment("avatar_torso", hip_mid, shoulder_mid, 0.18, materials["shirt"], shell_collection, segments=24)
    make_segment("avatar_shoulders", cgt["cgt_left_shoulder"], cgt["cgt_right_shoulder"], 0.105, materials["shirt"], shell_collection, segments=20)
    make_segment("avatar_pelvis", cgt["cgt_left_hip"], cgt["cgt_right_hip"], 0.12, materials["pants"], shell_collection, segments=20)

    for side in ("left", "right"):
        suffix = ".L" if side == "left" else ".R"
        prefix = f"cgt_{side}"

        make_segment(f"avatar_upper_arm{suffix}", cgt[f"{prefix}_shoulder"], cgt[f"{prefix}_elbow"], 0.055, materials["shirt"], shell_collection)
        make_segment(f"avatar_forearm{suffix}", cgt[f"{prefix}_elbow"], cgt[f"{prefix}_wrist"], 0.044, materials["skin"], shell_collection)
        make_segment(f"avatar_thigh{suffix}", cgt[f"{prefix}_hip"], cgt[f"{prefix}_knee"], 0.075, materials["pants"], shell_collection)
        make_segment(f"avatar_shin{suffix}", cgt[f"{prefix}_knee"], cgt[f"{prefix}_ankle"], 0.06, materials["pants"], shell_collection)
        make_segment(f"avatar_foot{suffix}", cgt[f"{prefix}_ankle"], cgt[f"{prefix}_foot_index"], 0.045, materials["shoe"], shell_collection)

        for joint in ("shoulder", "elbow", "wrist", "hip", "knee", "ankle"):
            radius = {
                "shoulder": 0.075,
                "elbow": 0.052,
                "wrist": 0.043,
                "hip": 0.068,
                "knee": 0.058,
                "ankle": 0.047,
            }[joint]
            material = materials["skin"] if joint in {"elbow", "wrist", "ankle"} else materials["joint"]
            make_sphere(f"avatar_{joint}{suffix}", cgt[f"{prefix}_{joint}"], radius, material, shell_collection)

    bone_segments = [
        ("avatar_palm.L", "DEF-hand.L", 0.046, "skin"),
        ("avatar_palm.R", "DEF-hand.R", 0.046, "skin"),
    ]
    for side_suffix in (".L", ".R"):
        for finger_name, radius in (
            ("thumb", 0.015),
            ("f_index", 0.013),
            ("f_middle", 0.014),
            ("f_ring", 0.013),
            ("f_pinky", 0.012),
        ):
            for index in (1, 2, 3):
                bone = f"{finger_name}.{index:02d}{side_suffix}"
                bone_segments.append((f"avatar_{finger_name}.{index:02d}{side_suffix}", bone, radius, "skin"))

    for object_name, bone_name, radius, material_key in bone_segments:
        if rig.pose.bones.get(bone_name) is None:
            print(f"Skipping missing bone: {bone_name}")
            continue
        make_bone_segment(object_name, rig, bone_name, radius, materials[material_key], shell_collection, helper_collection)

    head_target = make_bone_point_helper("avatar_head_target", rig, "head", 0.5, helper_collection)
    head = make_sphere(
        "avatar_head",
        head_target,
        0.13,
        materials["skin"],
        shell_collection,
        scale=(0.88, 0.82, 1.18),
    )
    add_head_features(head, materials["eye"], materials["mouth"], shell_collection)

    neck_target = make_bone_point_helper("avatar_neck_target", rig, "neck", 0.5, helper_collection)
    make_sphere("avatar_neck", neck_target, 0.055, materials["skin"], shell_collection, scale=(0.9, 0.9, 1.15))


def tidy_original_controls():
    for obj in bpy.data.objects:
        if obj.name.startswith("WGT-rig_"):
            obj.display_type = "WIRE"
            obj.hide_render = True
        elif obj.name.startswith("cgt_"):
            obj.hide_render = True

    for armature_name in ("metarig", "rig"):
        armature = bpy.data.objects.get(armature_name)
        if armature is None:
            continue
        armature.show_in_front = False
        armature.display_type = "WIRE"
        if armature.type == "ARMATURE":
            armature.data.display_type = "WIRE"
            armature.data.show_names = False
            armature.data.show_axes = False


def add_readme():
    text = bpy.data.texts.get(README_TEXT) or bpy.data.texts.new(README_TEXT)
    text.clear()
    text.write(
        "Quick avatar shell for 30_mediapipe_fixed_combined.blend\n"
        "\n"
        "This is a lightweight visible character pass, not final skinning. "
        "The body uses capsule-like mesh segments and soft joint spheres. "
        "Major body segments follow the existing MediaPipe cgt_* landmarks, "
        "while hands and fingers follow the driven Rigify deform bones so "
        "the shell reacts to the same finger controls as the rig.\n"
        "\n"
        "Generated collections:\n"
        "- AVATAR_SHELL: visible avatar meshes, materials, camera, and light.\n"
        "- AVATAR_HELPERS: hidden target empties and midpoint helpers.\n"
        "\n"
        "Original MediaPipe and Rigify setup is preserved. Replace this shell "
        "with a real weighted character mesh later if the motion direction "
        "looks good.\n"
    )


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_camera_and_light(shell_collection):
    bpy.ops.object.light_add(type="AREA", location=(0.0, -2.2, 2.7))
    light = bpy.context.object
    light.name = "avatar_key_light"
    light.data.name = "avatar_key_light_data"
    light.data.energy = 550.0
    light.data.size = 4.0
    link_to_collection(light, shell_collection)

    bpy.ops.object.camera_add(location=(0.0, -3.6, 1.05))
    camera = bpy.context.object
    camera.name = "avatar_preview_camera"
    camera.data.name = "avatar_preview_camera_data"
    camera.data.lens = 45
    look_at(camera, (0.0, -0.2, 0.95))
    link_to_collection(camera, shell_collection)
    bpy.context.scene.camera = camera


def configure_scene():
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 1400
    scene.eevee.taa_render_samples = 64
    scene.world.color = (0.78, 0.82, 0.88)

    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        pass

    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0


def render_preview():
    scene = bpy.context.scene
    scene.render.filepath = PREVIEW_PNG
    bpy.ops.render.render(write_still=True)
    print(f"Saved avatar preview: {PREVIEW_PNG}")


def save_file():
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND)
    print(f"Saved avatar blend: {OUTPUT_BLEND}")


def main():
    ensure_source_loaded()

    remove_collection(SHELL_COLLECTION)
    remove_collection(HELPER_COLLECTION)
    shell_collection = make_collection(SHELL_COLLECTION)
    helper_collection = make_collection(HELPER_COLLECTION)
    helper_collection.hide_viewport = True
    helper_collection.hide_render = True

    build_avatar(shell_collection, helper_collection)
    tidy_original_controls()
    add_readme()
    setup_camera_and_light(shell_collection)
    configure_scene()

    bpy.context.view_layer.update()
    save_file()
    render_preview()


if __name__ == "__main__":
    main()
