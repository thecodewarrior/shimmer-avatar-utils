from typing import cast

import bpy

from ..utils import select_objects, set_selection


class CreateCopyConstraintsOperator(bpy.types.Operator):
    """Add copy constraints to bones with matching names"""
    bl_idname = "shimmer_utils.create_copy_constraints"
    bl_label = "Create Copy Constraints"

    @classmethod
    def poll(cls, context):
        return (
                len(context.selected_objects) > 1
                and all(obj.type == 'ARMATURE' for obj in context.selected_objects)
                and context.active_object is not None
        )

    def execute(self, context):
        source_armature = context.active_object
        if source_armature is None or source_armature.type != 'ARMATURE':
            return {'CANCELLED'}
        target_armatures = [obj for obj in context.selected_objects if obj.name != source_armature.name]
        if any(obj.type != 'ARMATURE' for obj in target_armatures):
            return {'CANCELLED'}

        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        bpy.ops.object.mode_set(mode='EDIT', toggle=False)
        for target_armature in target_armatures:
            for edit_bone in target_armature.data.edit_bones:
                if edit_bone.name in source_armature.data.edit_bones:
                    edit_bone.roll = source_armature.data.edit_bones[edit_bone.name].roll

        bpy.ops.object.mode_set(mode='POSE', toggle=False)
        for target_armature in target_armatures:
            for pose_bone in target_armature.pose.bones:
                if pose_bone.name in source_armature.pose.bones:
                    for constraint in pose_bone.constraints:
                        pose_bone.constraints.remove(constraint)
                    constraint = cast(bpy.types.CopyTransformsConstraint, pose_bone.constraints.new('COPY_TRANSFORMS'))
                    constraint.target = source_armature
                    constraint.subtarget = pose_bone.name

        bpy.ops.object.mode_set(mode='OBJECT', toggle=False)

        return {'FINISHED'}
