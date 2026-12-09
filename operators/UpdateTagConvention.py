import logging
import re

import bpy

logger = logging.getLogger('shimmer.UpdateTagConvention')

legacy_pattern = re.compile(r'\[[^]]+=[^]]+]')
bracket_pattern = re.compile(r'\[([^]]+)]')
uv_tile_pattern = re.compile(r'(\d+),(\d+)$')

def update_tag(match: re.Match) -> str:
    return '[' + uv_tile_pattern.sub(r'\2:\1', match[1]).replace('=', ':').replace('use_keep', 'enable_keep') + ']'

class UpdateTagConvention(bpy.types.Operator):
    """Update tag convention from [name=value] to [name:value], and update uv tile from U,V to row:column"""
    bl_idname = "shimmer_utils.update_tag_convention"
    bl_label = "Update Tag Convention"

    @classmethod
    def poll(cls, context):
        return any(legacy_pattern.match(obj.name) for obj in context.scene.objects)

    def execute(self, context):
        for obj in bpy.data.objects:
            new_name = bracket_pattern.sub(update_tag, obj.name)
            if new_name != obj.name:
                logger.debug(f"Updating object tag convention `{obj.name}` -> `{new_name}`")
                obj.name = new_name
        for collection in bpy.data.collections:
            new_name = bracket_pattern.sub(update_tag, collection.name)
            if new_name != collection.name:
                logger.debug(f"Updating collection tag convention `{collection.name}` -> `{new_name}`")
                collection.name = new_name

        return {'FINISHED'}