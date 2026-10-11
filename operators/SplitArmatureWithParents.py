import bpy

from ..utils import select_bone


def dupe_name(name: str) -> str:
    return f'{name}##'

class SplitArmatureWithParents(bpy.types.Operator):
    """Add copy constraints to bones with matching names"""
    bl_idname = "shimmer_utils.split_armature_with_parents"
    bl_label = "Split Armature with Parents"

    @classmethod
    def poll(cls, context):
        return (
                context.object is not None
                and context.object.type == 'ARMATURE'
                and context.mode == 'EDIT_ARMATURE'
                and len(context.selected_editable_bones) > 0
        )

    def execute(self, context):
        armature = context.object
        if armature is None or armature.type != 'ARMATURE':
            return {'CANCELLED'}

        for bone in list(context.selected_editable_bones):
            armature.data.edit_bones.active = bone
            bpy.ops.armature.select_similar(type='CHILDREN')

        split_bone_names = [bone.name for bone in context.selected_editable_bones]
        parent_names: set[str] = set()

        for edit_bone in context.selected_editable_bones:
            if edit_bone.parent is not None and edit_bone.parent.name not in split_bone_names:
                parent_names.add(edit_bone.parent.name)

        print(f'splitting bones: {",".join(split_bone_names)}')
        print(f'duplicating parents: {",".join(parent_names)}')
        for parent_name in parent_names:
            bpy.ops.armature.select_all(action='DESELECT')
            select_bone(armature.data, parent_name)
            bpy.ops.armature.duplicate_rename(search=parent_name, replace=dupe_name(parent_name))

        for parent_name in parent_names:
            bone = armature.data.edit_bones[parent_name]
            if bone.parent is not None and bone.parent.name in parent_names:
                armature.data.edit_bones[dupe_name(parent_name)].parent = armature.data.edit_bones[dupe_name(bone.parent.name)]

        for split_name in split_bone_names:
            bone = armature.data.edit_bones[split_name]
            if bone.parent is not None and bone.parent.name in parent_names:
                bone.parent = armature.data.edit_bones[dupe_name(bone.parent.name)]

        bpy.ops.armature.select_all(action='DESELECT')
        for parent_name in parent_names:
            armature.data.edit_bones[dupe_name(parent_name)].select = True
        for split_name in split_bone_names:
            armature.data.edit_bones[split_name].select = True
        armature_names = set(obj.name for obj in bpy.data.objects if obj.type == 'ARMATURE')
        bpy.ops.armature.separate()

        new_armature = next((obj for obj in bpy.data.objects if obj.type == 'ARMATURE' and obj.name not in armature_names), None)
        if new_armature is not None:
            for parent_name in parent_names:
                new_armature.data.bones[dupe_name(parent_name)].name = parent_name

        return {'FINISHED'}
