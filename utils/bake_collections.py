import os
import bpy
import mathutils

from . import deselect_all, set_selection, merge_armatures, purge_all, get_tags, get_tag, has_tag

def cats_join(objects):
    print(f'joining meshes: {objects}')
    set_selection(objects)
    bpy.ops.cats_manual.join_meshes_selected()
    return bpy.context.active_object

def bake_collection(collection: bpy.types.Collection, export_directory: str):
    deselect_all()
    file = collection.name
    filepath = os.path.join(export_directory, file) + ".fbx"
    file_name = file.split('/')[-1]

    # create empty baked collection
    if file + ' baked' in collection.children:
        baked_collection = collection.children[file + ' baked']
    else:
        bpy.ops.collection.create(name=file + ' baked')
        baked_collection = bpy.data.collections[file + ' baked']
        baked_collection.use_fake_user = False
        collection.children.link(baked_collection)

    for obj in list(baked_collection.objects):
        baked_collection.objects.unlink(obj)
    purge_all()

    # find the fbx scale from tags
    fbx_scale = None
    for obj in collection.objects:
        if obj.type == 'EMPTY' and get_tag(obj, 'fbx.unit') == 'meter':
            fbx_scale = 'FBX_SCALE_UNITS'
        if obj.type == 'EMPTY' and get_tag(obj, 'fbx.unit') == 'cm':
            fbx_scale = 'FBX_SCALE_NONE'

    # add the fbx scale if missing
    if fbx_scale is None:
        if os.path.exists(filepath):
            marker_name = '[fbx.unit=cm]'
            fbx_scale = 'FBX_SCALE_NONE'
        else:
            marker_name = '[fbx.unit=meter]'
            fbx_scale = 'FBX_SCALE_UNITS'
        if marker_name not in bpy.data.objects:
            bpy.ops.object.add(type='EMPTY')
            new_marker = bpy.context.active_object
            new_marker.name = marker_name
            new_marker.users_collection[0].objects.unlink(new_marker)
        collection.objects.link(bpy.data.objects[marker_name])

    floor_z = 0
    meshes: dict[str, list[bpy.types.Object]] = {}
    renamed = {}
    force_armatures = {}
    input_objects: list[bpy.types.Object] = []
    input_objects += list(collection.objects)

    # accumulate objects
    for child in collection.children:
        if not child.name.endswith(' baked'):
            input_objects += list(child.objects)
            if has_tag(child, 'mesh'):
                rename = get_tag(child, 'mesh')
                for obj in child.objects:
                    renamed[obj] = rename
            if has_tag(child, 'force_armature'):
                armature_name = get_tag(child, 'force_armature')
                if armature_name in bpy.data.objects:
                    for obj in child.objects:
                        force_armatures[obj] = bpy.data.objects[armature_name]
                else:
                    print(f'no armature named {armature_name}')
    input_objects = sorted(set(input_objects), key=lambda obj: obj.name)

    #print('all objects:')
    #print('\n'.join(obj.name for obj in input_objects))

    masks = set(get_tag(obj, 'mask') for obj in input_objects if has_tag(obj, 'mask'))

    armatures = {}
    # duplicate/process objects, potentially scan for floor tags separately and iterate only meshes
    for obj in input_objects:
        if obj.type == 'EMPTY' and has_tag(obj, 'floor'):
            floor_z = obj.location.z
        if obj.type == 'MESH':
            baked_object = obj.copy()
            baked_object.data = baked_object.data.copy()
            baked_collection.objects.link(baked_object)
            if obj in renamed:
                submesh = renamed[obj]
            elif has_tag(obj, 'mesh'):
                submesh = get_tag(obj, 'mesh')
            else:
                submesh = file_name
            if submesh not in meshes:
                meshes[submesh] = []
            meshes[submesh].append(baked_object)
            set_selection([baked_object])
            bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
            print(f'cloned object {obj.name} -> {baked_object.name}')

            if obj in force_armatures:
                armature_modifier = next((m for m in baked_object.modifiers if m.type == 'ARMATURE'), None)
                if armature_modifier is None:
                    print(f'adding forced armature modifier to {obj.name}')
                    bpy.ops.object.modifier_add(type='ARMATURE')
                    armature_modifier = next((m for m in baked_object.modifiers if m.type == 'ARMATURE'), None)
                print(f'applying forced armature {force_armatures[obj]} to {obj.name}')
                armature_modifier.object = force_armatures[obj]

            for modifier in baked_object.modifiers:
                if modifier.type == 'MASK':
                    bpy.ops.object.modifier_remove(modifier=modifier.name)

            for mask in masks:
                if mask in baked_object.vertex_groups:
                    bpy.ops.object.modifier_add(type='MASK')
                    baked_object.modifiers[-1].invert_vertex_group = True
                    baked_object.modifiers[-1].vertex_group = mask

            for modifier in baked_object.modifiers:
                if modifier.type == 'ARMATURE':
                    armature = armatures.get(modifier.object.name)
                    if not armature:
                        armature = modifier.object.copy()
                        armature.data = armature.data.copy()
                        baked_collection.objects.link(armature)
                        armatures[modifier.object.name] = armature
                        print(f'cloned armature {modifier.object.name} -> {armature.name}')
                    modifier.object = armature
                else:
                    bpy.ops.object.modifier_apply(modifier=modifier.name)
    armatures = sorted(armatures.values(), key=lambda obj: obj.location.z)

    def get_armature_priority(obj: bpy.types.Object):
        if not has_tag(obj, 'merge_priority'):
            return 0
        try:
            return float(get_tag(obj, 'merge_priority'))
        except e:
            return 0

    armatures = sorted(armatures, key=get_armature_priority, reverse=True)

    origins = {mesh_name: sum([m.location for m in mesh_list], start=mathutils.Vector((0, 0, 0))) / len(mesh_list) for
               mesh_name, mesh_list in meshes.items()}

    main_armature = None
    synthetic_armature = None
    if len(armatures) > 1:
        main_armature = armatures[0]
        merge_armatures(main_armature, armatures[1:])
    elif len(armatures) == 1:
        main_armature = armatures[0]
    else:
        bpy.ops.object.armature_add(radius=0.1, align='WORLD', location=(0, 0, 0))
        synthetic_armature = bpy.context.active_object
        synthetic_armature.users_collection[0].objects.unlink(synthetic_armature)
        baked_collection.objects.link(synthetic_armature)
        synthetic_armature.data.bones[0].name = file_name
        main_armature = synthetic_armature
    main_armature = bpy.data.objects[main_armature.name]
    set_selection([main_armature] + [m for l in meshes.values() for m in l])

    bpy.ops.object.parent_set(type='OBJECT')
    bpy.context.scene.armature = main_armature.name  # why do I have to do this? this attribute isn't in the docs
    merged_meshes = {}
    for mesh_name, mesh_list in meshes.items():
        is_static = not any(mod.type == 'ARMATURE' for mesh in mesh_list for mod in mesh.modifiers)
        print(f'merged center for {mesh_name} = {origins[mesh_name]}')
        merged = cats_join(mesh_list) if len(mesh_list) > 1 else mesh_list[0]
        merged.name = mesh_name
        merged_meshes[mesh_name] = merged
        if is_static:
            set_selection([merged])
            bpy.ops.object.parent_clear()
            bpy.context.scene.cursor.location = origins[mesh_name]
            bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
            merged.location.z -= floor_z
        else:
            for mod in merged.modifiers:
                if mod.type == 'ARMATURE':
                    mod.object = main_armature

    set_selection([main_armature])
    main_armature.animation_data_clear()
    bpy.ops.object.mode_set(mode='POSE', toggle=False)
    try:
        bpy.ops.cats_manual.pose_to_rest()
    except RuntimeError as e:
        if 'bpy.ops.object.hide_view_clear.poll' not in str(e):
            raise e
    for pose_bone in main_armature.pose.bones:
        for constraint in pose_bone.constraints:
            pose_bone.constraints.remove(constraint)
    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
    if 'Armature' in bpy.data.objects:
        bpy.data.objects['Armature'].name = '_Armature'
    main_armature.name = 'Armature'

    if synthetic_armature:
        baked_collection.objects.unlink(synthetic_armature)
    else:
        set_selection([main_armature])
        main_armature.location.z -= floor_z
        bpy.ops.object.transform_apply(location=True)

    set_selection(baked_collection.objects)

    filedir = os.path.dirname(filepath)
    os.makedirs(filedir, exist_ok=True)

    bpy.ops.export_scene.fbx(
        filepath=filepath,
        check_existing=False,
        use_selection=True,
        apply_scale_options=fbx_scale,
    )

    collection.children.unlink(baked_collection)
    purge_all()
