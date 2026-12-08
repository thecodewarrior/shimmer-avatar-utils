import bpy

from ..data import get_shimmer_scene_data
from ..utils.bake_collections_v2 import bake_collection


class ExportCollectionsOperator(bpy.types.Operator):
    """Tooltip"""
    bl_idname = "shimmer_utils.export_collections"
    bl_label = "Export Collections"

    export_collection: bpy.props.StringProperty(name='collection')

    @classmethod
    def poll(cls, context):
        return (
                get_shimmer_scene_data(context.scene).export_directory
                and get_shimmer_scene_data(context.scene).export_collection_name
                and context.view_layer.layer_collection.children[get_shimmer_scene_data(context.scene).export_collection_name]
        )

    def execute(self, context):
        export_directory = get_shimmer_scene_data(context.scene).export_directory
        export_collection_name = get_shimmer_scene_data(context.scene).export_collection_name
        debug_halt = get_shimmer_scene_data(context.scene).debug_halt
        root_collection = context.view_layer.layer_collection.children[export_collection_name]
        root_collection.hide_viewport = False
        for collection in bpy.data.collections[export_collection_name].children:
            if self.export_collection != "" and collection.name != self.export_collection:
                continue
            was_hidden = root_collection.children[collection.name].hide_viewport
            root_collection.children[collection.name].hide_viewport = False
            bake_collection(collection, export_directory, debug_halt)
            if debug_halt == 'NONE':
                root_collection.children[collection.name].hide_viewport = was_hidden
        return {'FINISHED'}
