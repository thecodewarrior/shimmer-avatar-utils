import bpy
import re


def if_none(value, default):
    return default if value is None else value


def assert_not_master():
    if bpy.context.scene.name == 'master':
        raise Exception('Error: attempted to alter master scene')


def duplicate_master_scene(copy_name):
    if copy_name in bpy.data.scenes:
        bpy.context.window.scene = bpy.data.scenes[copy_name]
        assert_not_master()
        bpy.ops.scene.delete()

    bpy.context.window.scene = bpy.data.scenes['master']
    bpy.ops.scene.new(type='FULL_COPY')
    assert_not_master()
    bpy.context.scene.name = copy_name


def deselect_all(objects=None):
    for obj in if_none(objects, bpy.context.scene.objects):
        obj.select = False
    if objects is None:
        for layer in bpy.context.scene.view_layers:
            layer.objects.active = None


def select_objects(objects):
    for object in objects:
        object.hide_set(False)
        object.select = True


def set_selection(objects):
    deselect_all()
    if len(objects) > 0:
        bpy.context.view_layer.objects.active = objects[0]
        select_objects(objects)


suffix_pattern = re.compile('\\.\\d+$')


def find_objects(test, collection=None):
    return [obj for obj in if_none(collection, bpy.context.scene.objects) if
            test(obj, re.sub(suffix_pattern, '', obj.name))]


def find_object(target_name, optional=False, collection=None):
    matches = find_objects(lambda obj, obj_name: obj_name == target_name, collection=collection)

    if len(matches) == 0:
        if optional:
            print(f'no object found for "{target_name}"')
            return None
        else:
            raise Exception('Object not found: ' + target_name)
    elif len(matches) > 1:
        raise Exception(f'Multiple objects found for "{target_name}": ' + ''.join(str(obj) for obj in matches))
    print(f'found object for "{target_name}": {matches[0]}')
    return matches[0]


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

def merge_armatures(destination, sources):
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
    for bone in source.data.bones:
        if bone.name in destination.data.bones:
            bone.name = bone.name + '##join'

    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
    deselect_all()
    select_objects([destination, source])
    bpy.context.view_layer.objects.active = destination
    bpy.ops.object.join()
    bpy.ops.object.mode_set(mode='EDIT', toggle=False)
    for edit_bone in destination.data.edit_bones:
        new_parent_name = edit_bone.parent.basename[0:-6] if edit_bone.parent and edit_bone.parent.basename.endswith(
            '##join') else ""
        if new_parent_name in destination.data.edit_bones:
            edit_bone.parent = destination.data.edit_bones[new_parent_name]
        edit_bone.select = edit_bone.basename.endswith('##join')
    bpy.ops.armature.delete()
    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)

def purge_all():
    for i in range(0, 10):
        if 'CANCELLED' in bpy.ops.outliner.orphans_purge():
            return
