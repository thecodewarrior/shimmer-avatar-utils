import bpy

from ..data import get_shimmer_scene_data


class SortExportCollectionsOperator(bpy.types.Operator):
    """Sort export collections"""
    bl_idname = "shimmer_utils.sort_export_collections"
    bl_label = "Sort Export Collections"

    @classmethod
    def poll(cls, context):
        return get_shimmer_scene_data(context.scene).export_collection_name in bpy.data.collections

    def execute(self, context):
        export_root = bpy.data.collections[get_shimmer_scene_data(context.scene).export_collection_name]
        children = sorted(export_root.children, key=lambda x: x.name)

        for child in children:
            export_root.children.unlink(child)

        for child in children:
            export_root.children.link(child)

        return {'FINISHED'}