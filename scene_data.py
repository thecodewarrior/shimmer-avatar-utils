import bpy


class BoneMappingItem(bpy.types.PropertyGroup):
    source: bpy.props.StringProperty(name='Source Pattern', description='The source pattern')
    destination: bpy.props.StringProperty(
        name='Destination Pattern',
        description='The result pattern (use \\1, \\2, ... to reference capture groups form the source pattern)'
    )


class CodeUtilsData(bpy.types.PropertyGroup):
    export_directory: bpy.props.StringProperty(
        name='Export Directory',
        description='The root directory for the export collections operation',
        options=set(),
    )
    export_collection_name: bpy.props.StringProperty(
        name='Export Collection',
        description='The root collection name for the export collections operation',
        options=set(),
        default='export'
    )
    bone_mappings: bpy.props.CollectionProperty(
        name='Bone Mappings',
        type=BoneMappingItem,
    )
