import bpy


class DeleteGroupProperties(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty(name="Name")
    delete: bpy.props.BoolProperty(name="Delete")


class ShimmerCollectionExportData(bpy.types.PropertyGroup):
    delete_groups: bpy.props.CollectionProperty(type=DeleteGroupProperties, name="Delete groups")
