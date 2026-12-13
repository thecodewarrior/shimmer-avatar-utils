
import bpy

class AddMarkerEmpty(bpy.types.Operator):
    """Add a marker empty (just an empty with a small radius)"""
    bl_idname = "shimmer_utils.add_marker_empty"
    bl_label = "Add Marker Empty"

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        bpy.ops.object.empty_add(type='PLAIN_AXES', radius=0.1, location=(0, 0, 0))
        return {'FINISHED'}