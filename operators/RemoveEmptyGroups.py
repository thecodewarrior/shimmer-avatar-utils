import bpy

from ..utils.remove_empty_groups import remove_empty_groups


class RemoveEmptyGroupsOperator(bpy.types.Operator):
    """Remove groups with no vertices"""
    bl_idname = "shimmer_utils.remove_empty_groups"
    bl_label = "Remove Empty Groups"

    @classmethod
    def poll(cls, context):
        return (
                context.object is not None
                and context.object.type in ['ARMATURE', 'MESH']
        )

    def execute(self, context):
        remove_empty_groups(context.object)
        return {'FINISHED'}
