import bpy


class BoneMappingItem(bpy.types.PropertyGroup):
    source: bpy.props.StringProperty(name='Source Pattern', description='The source pattern')
    destination: bpy.props.StringProperty(
        name='Destination Pattern',
        description='The result pattern (use \\1, \\2, ... to reference capture groups form the source pattern)'
    )

class ShimmerData(bpy.types.PropertyGroup):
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
    debug_halt: bpy.props.EnumProperty(
        name='Debug Halt',
        description = 'When to halt the export for debugging',
        default='NONE',
        items=[
            ('NONE', 'None', "Don't halt"),
            ('AFTER_CLONE', 'After cloning', 'After cloning'),
            ('AFTER_MERGE', 'After merging', 'After merging'),
            ('BEFORE_EXPORT', 'Before exporting', 'Before exporting'),
        ]
    )
    bone_mappings: bpy.props.CollectionProperty(
        name='Bone Mappings',
        type=BoneMappingItem,
    )

def get_shimmer_data(scene: bpy.types.Scene) -> bpy.types.AnyType:
    return scene.code_utils_data
