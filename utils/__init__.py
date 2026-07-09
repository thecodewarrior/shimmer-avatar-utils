from typing import TypeVar, Sequence
import re
import logging

import bpy
from bpy.types import Object

logger = logging.getLogger('shimmer.utils')
T = TypeVar('T')


def if_none(value: T | None, default: T) -> T:
    return default if value is None else value


def deselect(objects: Sequence[Object]) -> None:
    logger.debug(f"Deselecting {len(objects)} objects: [{', '.join(obj.name for obj in objects)}]")
    for obj in bpy.context.scene.objects:
        obj.select_set(False)
    for layer in bpy.context.scene.view_layers:
        if layer.objects.active in objects:
            layer.objects.active = None


def deselect_all():
    logger.debug("Deselecting all selected objects")
    deselect(bpy.context.selected_objects)


def select_objects(objects: Sequence[Object]):
    logger.debug(f"Unhiding and selecting {len(objects)} objects: [{', '.join(obj.name for obj in objects)}]")
    for obj in objects:
        obj.hide_set(False)
        obj.select_set(True)


def set_selection(objects: Sequence[Object]):
    deselect_all()
    if len(objects) > 0:
        bpy.context.view_layer.objects.active = objects[0]
        select_objects(objects)


def set_active_object(obj: Object | None) -> None:
    bpy.context.view_layer.objects.active = obj


def transfer_weights(obj, dest_name, sources):
    if dest_name not in obj.vertex_groups:
        obj.vertex_groups.new(name=dest_name)

    dest_group = obj.vertex_groups[dest_name]
    dest_group.remove([vertex.index for vertex in obj.data.vertices])

    for vertex in obj.data.vertices:
        for element in vertex.groups:
            source_group = obj.vertex_groups[element.group]
            factor = sources.get(source_group.name, 0)
            if factor >= 1:
                dest_group.add([vertex.index], element.weight * factor, 'ADD')
                source_group.remove([vertex.index])
            elif factor > 0:
                dest_group.add([vertex.index], element.weight * factor, 'ADD')
                source_group.add([vertex.index], element.weight * factor, 'SUBTRACT')


def merge_armatures(destination: Object, sources: Sequence[Object]):
    for source in sources:
        if source.mode != 'OBJECT':
            raise Exception('Error: armature ' + source.name + ' is in invalid mode ' + source.mode)
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for modifier in obj.modifiers:
                if modifier.type == 'ARMATURE' and modifier.object in sources:
                    modifier.object = destination
        if obj.parent in sources:
            obj.parent = destination

    for source in sources:
        merge_single_armature(destination, source)


def merge_single_armature(destination, source):
    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
    deselect_all()
    select_objects([destination, source])
    bpy.ops.object.transform_apply(rotation=True, scale=True)
    bpy.context.view_layer.objects.active = destination

    bpy.ops.object.mode_set(mode='EDIT', toggle=False)
    bone_rolls = {edit_bone.name: edit_bone.roll for edit_bone in
                  list(source.data.edit_bones) + list(destination.data.edit_bones)}
    logger.info(f"bone roll count: {len(bone_rolls)}")

    for bone in source.data.bones:
        if bone.name in destination.data.bones:
            bone.name = bone.name + '##join'

    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
    bpy.ops.object.join()
    bpy.ops.object.mode_set(mode='EDIT', toggle=False)
    for edit_bone in destination.data.edit_bones:
        new_parent_name = edit_bone.parent.name[0:-6] if edit_bone.parent and edit_bone.parent.name.endswith(
            '##join') else ""
        if new_parent_name in destination.data.edit_bones:
            edit_bone.parent = destination.data.edit_bones[new_parent_name]
        edit_bone.select = edit_bone.name.endswith('##join')
    bpy.ops.armature.delete()
    for edit_bone in destination.data.edit_bones:
        if edit_bone.name in bone_rolls:
            edit_bone.roll = bone_rolls[edit_bone.name]
    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)


def apply_modifiers(obj, modifiers=None):
    set_selection([obj])
    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
    modifiers = modifiers if modifiers is not None else [m.name for m in obj.modifiers if m.type != 'ARMATURE']
    for modifier in modifiers:
        bpy.ops.object.modifier_apply(modifier=modifier)


def purge_all():
    logger.debug("Purging all orphaned objects")
    for i in range(0, 10):
        if 'CANCELLED' in bpy.ops.outliner.orphans_purge():
            return


tag_pattern = re.compile(r'\[([^]=]+)(?:=([^]=]+))?]')


def get_tags(name_or_obj: str | bpy.types.ID) -> dict[str, str]:
    name = name_or_obj if isinstance(name_or_obj, str) else name_or_obj.name
    matches: list[tuple[str, str]] = tag_pattern.findall(name)
    return {key.strip(): value.strip() for key, value in matches}


def has_tag(name_or_obj: str | bpy.types.ID, tag: str) -> bool:
    return tag in get_tags(name_or_obj)


def get_tag(name_or_obj: str | bpy.types.ID, tag: str) -> str | None:
    return get_tags(name_or_obj).get(tag)


def format_tags(tags: dict[str, str]) -> str:
    return ' '.join(f'[{name}={value}]' if value else f'[{name}]' for name, value in tags.items())
