import bpy

from ..data import get_collection_export_data

class ShimmerCollectionExportPanel(bpy.types.Panel):
    bl_idname = 'COLLECTION_PT_shimmer_export_settings'
    bl_label = "Shimmer Settings"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'collection'
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.collection is not None

    def draw_header(self, context):
        pass

    def draw(self, context):
        self.layout.label(text=f"Collection: {context.collection.name}")
        col = self.layout.column(heading="Delete groups")
        for group in get_collection_export_data(context.collection).delete_groups:
            row = col.row()
            row.prop(group, "name")
            row.prop(group, "delete")
        # col.operator


# class ObjectSelectPanel(bpy.types.Panel):
#     bl_idname = "OBJECT_PT_shimmer_export"
#     bl_label = "Shimmer Export Settings"
#     bl_space_type = 'PROPERTIES'
#     bl_region_type = 'WINDOW'
#     bl_context = "collection"
#     bl_options = {'DEFAULT_CLOSED'}
#
#     @classmethod
#     def poll(cls, context):
#         root_name = get_shimmer_scene_data(context.scene).export_collection_name
#         return context.collection is not None  # and root_name and bpy.data.collections[root_name] and context.collection in bpy.data.collections[root_name].children
#
#     def draw_header(self, context):
#         pass
#
#     def draw(self, context):
#         layout = self.layout
#
#         # col = self.layout.column(heading="Delete groups")
#         # for group in context.collection.shimmer_export_props.delete_groups:
#         #     row = col.row()
#         #     row.prop(group, "name")
#         #     row.prop(group, "delete")
#         box = layout.box()
#         box.label(text="Selection Tools")
#         box.operator("object.select_all").action = 'TOGGLE'
#         row = box.row()
#         row.operator("object.select_all").action = 'INVERT'
#         row.operator("object.select_random")
