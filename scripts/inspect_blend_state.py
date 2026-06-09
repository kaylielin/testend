import bpy


def object_summary(name):
    obj = bpy.data.objects.get(name)
    if obj is None:
        print(f"{name}: MISSING")
        return

    props = getattr(obj, "cgt_props", None)
    target = getattr(props, "target", None) if props is not None else None
    target_bone = getattr(target, "target_bone", "") if target is not None else ""
    driver_type = getattr(props, "driver_type", "") if props is not None else ""
    constraints = [
        f"{c.name}:{c.type}:{getattr(c, 'target_space', '')}:{getattr(c, 'owner_space', '')}"
        for c in obj.constraints
    ]
    print(f"{name}: driver={driver_type} target_bone={target_bone} constraints={constraints}")


names = [
    "cgt_wrist.L",
    "cgt_wrist.R",
    "cgt_thumb_cmc.L",
    "cgt_thumb_cmc.R",
    "cgt_index_finger_mcp.L",
    "cgt_index_finger_mcp.R",
    "cgt_left_wrist",
    "cgt_right_wrist",
    "cgt_left_elbow",
    "cgt_right_elbow",
    "cgt_left_shoulder",
    "cgt_right_shoulder",
    "cgt_hip_center",
    "cgt_shoulder_center",
    "cgt_pose_location",
]

print("ARMATURES", [obj.name for obj in bpy.data.objects if obj.type == "ARMATURE"])
for name in names:
    object_summary(name)
    obj = bpy.data.objects.get(name)
    if obj is not None:
        print(
            f"  transform loc={tuple(round(v, 4) for v in obj.location)} "
            f"rot={tuple(round(v, 4) for v in obj.rotation_euler)} "
            f"anim={bool(obj.animation_data and obj.animation_data.action)}"
        )

rig = bpy.data.objects.get("rig")
if rig is not None:
    interesting = [
        bone.name
        for bone in rig.pose.bones
        if bone.name.startswith(("hand_", "upper_arm", "forearm", "torso", "chest"))
    ][:80]
    print("RIG_BONES", interesting)
    print("RIG_ANIM", bool(rig.animation_data and rig.animation_data.action))
    print("RIG_POSE_ANIM_BONES", [
        bone.name for bone in rig.pose.bones
        if any(abs(v) > 1e-5 for v in bone.rotation_euler)
    ][:80])
    for bone_name in [
        "torso",
        "chest",
        "upper_arm_fk.L",
        "upper_arm_fk.R",
        "forearm_tweak.L",
        "forearm_tweak.R",
        "hand_ik.L",
        "hand_ik.R",
        "thumb.01.L",
        "thumb.01.R",
        "f_index.01.L",
        "f_index.01.R",
    ]:
        bone = rig.pose.bones.get(bone_name)
        if bone is None:
            continue
        constraints = []
        for constraint in bone.constraints:
            target_name = getattr(getattr(constraint, "target", None), "name", None)
            constraints.append(
                f"{constraint.name}:{constraint.type}:target={target_name}:"
                f"mute={constraint.mute}:influence={round(constraint.influence, 3)}"
            )
        print(f"RIG_BONE {bone_name} constraints={constraints}")
print("ACTIONS", [action.name for action in bpy.data.actions], len(bpy.data.actions))
