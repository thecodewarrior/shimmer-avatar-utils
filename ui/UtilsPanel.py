import os
import bpy

from ..data import get_shimmer_scene_data


class ExportCollectionsPanel(bpy.types.Panel):
    bl_idname = 'VIEW3D_PT_shimmer_utils__export_collections'
    bl_category = "Shimmer"
    bl_label = "Export Collections"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'

    def draw(self, context):
        layout = self.layout
        scn = context.scene

        col = layout.column()
        col.operator('shimmer_utils.sort_export_collections', icon="SORTALPHA", text='Sort Collections')

        root_name = get_shimmer_scene_data(scn).export_collection_name
        col = layout.column(align=True, heading='Export')
        if root_name in bpy.data.collections:
            for collection in bpy.data.collections[root_name].children:
                col.operator(
                    'shimmer_utils.export_collections',
                    icon="EXPORT",
                    text=collection.name
                ).export_collection = collection.name

        row = layout.row(align=True)
        row.prop(get_shimmer_scene_data(scn), 'export_directory', text='Directory')
        row.operator("shimmer_utils.export_directory_file_selector", icon="FILE_FOLDER", text="")
        col = layout.column()
        col.prop(get_shimmer_scene_data(scn), 'export_collection_name', text='Collection')
        col.prop(get_shimmer_scene_data(scn), 'debug_halt', text='Debug Halt')


class OtherPanel(bpy.types.Panel):
    bl_idname = 'VIEW3D_PT_shimmer_utils__other'
    bl_category = "Shimmer"
    bl_label = "Other"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'

    def draw(self, context):
        layout = self.layout
        scn = context.scene

        col = layout.column()
        col.operator('shimmer_utils.remove_empty_groups', icon="GROUP_VERTEX", text='Remove Empty Groups')
        col.operator('shimmer_utils.remove_empty_shapekeys', icon="SHAPEKEY_DATA", text='Remove Empty Shape Keys')
        col.operator('shimmer_utils.create_bone_mesh', icon="BONE_DATA", text='Create Bone Mesh')
        col.operator('shimmer_utils.create_copy_constraints', icon="BONE_DATA", text='Create Copy Constraints')
        col.operator('shimmer_utils.split_armature_with_parents', icon="BONE_DATA", text='Split Armature with Parents')

class ExportDirectoryFileSelector(bpy.types.Operator):
    bl_idname = "shimmer_utils.export_directory_file_selector"
    bl_label = "Select Export Root"

    directory: bpy.props.StringProperty(
        name="Export Root",
        description="Where I will save my stuff"
    )

    def execute(self, context):
        userpath = self.directory
        print('Selected path: ' + userpath)
        if not os.path.isdir(userpath):
            msg = "Please select a directory not a file\n" + userpath
            self.report({'WARNING'}, msg)
            return {'CANCELLED'}
        context.scene.shimmer_utils_data.export_directory = userpath
        return {'FINISHED'}

    def invoke(self, context, event) -> None:
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
