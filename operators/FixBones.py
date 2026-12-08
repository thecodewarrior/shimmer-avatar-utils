import bpy


class FixBonesOperator(bpy.types.Operator):
    """Fix bone names"""
    bl_idname = "shimmer_utils.fix_bones"
    bl_label = "Fix Bones"

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type in ['ARMATURE', 'MESH']

    def execute(self, context):
        return {'FINISHED'}