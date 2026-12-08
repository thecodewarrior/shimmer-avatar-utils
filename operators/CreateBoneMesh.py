import bpy

from ..utils.generate_bone_mesh import generate_bone_mesh


class CreateBoneMeshOperator(bpy.types.Operator):
    """Create a mesh that tracks all the bones in the selected armature"""
    bl_idname = "shimmer_utils.create_bone_mesh"
    bl_label = "Create Bone Mesh"

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == 'ARMATURE'

    def execute(self, context):
        generate_bone_mesh(context.collection, context.object.name + '_bones', context.object)
        return {'FINISHED'}
