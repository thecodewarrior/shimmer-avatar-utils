import os
import logging
from itertools import groupby
from typing import Literal, cast, Iterable

import bpy
import bmesh
import mathutils
from dataclasses import dataclass

from bpy.types import Collection, Object, ArmatureModifier, Mesh

from . import deselect_all, set_selection, merge_armatures, purge_all, get_tags, get_tag, has_tag, \
    format_tags, set_active_object

logger = logging.getLogger('shimmer.bake_collections_v2')
FbxScaleType = Literal["FBX_SCALE_NONE", "FBX_SCALE_UNITS", "FBX_SCALE_CUSTOM", "FBX_SCALE_ALL"]
FBX_SCALE_UNITS: FbxScaleType = "FBX_SCALE_UNITS"
FBX_SCALE_NONE: FbxScaleType = "FBX_SCALE_NONE"
BAKED_SUFFIX = ' baked'


@dataclass
class BuildMetadata:
    fbx_scale: FbxScaleType
    floor_z: float
    masks: list[str]
    deletes: list[str]
    keeps: list[str]
    uv_tiles: dict[str, tuple[int, int]]
    blendshapes: dict[str, float]


@dataclass
class MeshInfo:
    original_object: Object
    submesh: str
    armatures: list[Object]
    baked_object: Object | None
    uv_tile: tuple[int, int]
    use_keep: bool


class ArmatureCloneSet:
    baked_collection: Collection
    armatures: dict[str, Object]

    def __init__(self, baked_collection: Collection) -> None:
        self.baked_collection = baked_collection
        self.armatures = {}

    def get_armature_clone(self, existing_armature: Object) -> Object:
        if existing_armature.name in self.armatures:
            return self.armatures[existing_armature.name]
        logger.debug(f"Cloning armature {existing_armature.name}")
        cloned_armature = existing_armature.copy()
        cloned_armature.data = cloned_armature.data.copy()
        self.baked_collection.objects.link(cloned_armature)
        self.armatures[existing_armature.name] = cloned_armature
        logger.debug(f'Cloned armature {existing_armature.name} -> {cloned_armature.name}')
        return cloned_armature

    def armature_merge_set(self) -> list[Object]:
        def parse_priority(obj: Object):
            if not has_tag(obj, 'merge_priority'):
                return 0
            try:
                return float(get_tag(obj, 'merge_priority'))
            except ValueError:
                return 0

        return sorted(self.armatures.values(), key=lambda obj: (-parse_priority(obj), obj.location.z))

def collect_tags(tag_name: str, objects: Iterable[bpy.types.ID]) -> list[str]:
    return [x for x in (get_tag(obj, tag_name) for obj in objects) if x is not None]

def collect_build_metadata(collection: Collection, filepath: str) -> BuildMetadata:
    logger.info("Collecting build metadata")
    # find the fbx scale from tags
    fbx_scale: FbxScaleType | None = None
    for obj in collection.objects:
        if obj.type == 'EMPTY' and get_tag(obj, 'fbx.unit') == 'meter':
            logger.debug("  Found meter tagged object")
            fbx_scale = FBX_SCALE_UNITS
        if obj.type == 'EMPTY' and get_tag(obj, 'fbx.unit') == 'cm':
            logger.debug("  Found centimeter tagged object")
            fbx_scale = FBX_SCALE_NONE

    # add the fbx scale if missing
    if fbx_scale is None:
        logger.debug("  No scale tagged object, adding one")
        if os.path.exists(filepath):
            logger.debug("    Output file exists, using centimeter tag")
            marker_name = '[fbx.unit=cm]'
            fbx_scale = FBX_SCALE_NONE
        else:
            logger.debug("    Output file does not exist, using meter tag")
            marker_name = '[fbx.unit=meter]'
            fbx_scale = FBX_SCALE_UNITS
        if marker_name not in bpy.data.objects:
            logger.debug("    Existing marker object not found, creating a new one")
            bpy.ops.object.add(type='EMPTY')
            new_marker = bpy.context.active_object
            new_marker.name = marker_name
            new_marker.users_collection[0].objects.unlink(new_marker)
        collection.objects.link(bpy.data.objects[marker_name])

    masks = collect_tags('mask', collection.all_objects)
    logger.debug(f"  Found masks: {', '.join(masks)}")
    deletes = collect_tags('delete', collection.all_objects)
    logger.debug(f"  Found deletes: {', '.join(deletes)}")
    keeps = collect_tags('keep', collection.all_objects)
    logger.debug(f"  Found keeps: {', '.join(keeps)}")
    floor_z = min((obj.location.z for obj in collection.all_objects if has_tag(obj, 'floor')), default=0.0)
    logger.debug(f"  Found floor Z: {floor_z}")

    def parse_group_tile(value: str) -> tuple[str, tuple[int, int]] | None:
        split_value = value.split(':')
        group_name = split_value[0]
        if len(split_value) != 2:
            logger.error(f"invalid group tile string {value} (missing ':' separator)")
            return None
        tile = parse_uv_tile(split_value[1])
        return group_name, tile

    parsed_tiles = [parse_group_tile(value) for value in collect_tags('group_tile', collection.all_objects)]
    uv_tiles = {group_name: tile for group_name, tile in parsed_tiles}
    for group_name, tile in uv_tiles.items():
        logger.debug(f"  Found group tile: {group_name} -> {tile}")

    def parse_blendshape(value: str) -> tuple[str, float]:
        split_value = value.split(':')
        if len(split_value) != 2:
            logger.error(f"invalid blendshape string {value} (missing ':' separator)")
            return split_value[0], 0
        try:
            return split_value[0], float(split_value[1])
        except ValueError:
            logger.error(f"invalid blendshape weight string {split_value[1]} for blendshape {split_value[0]}")
            return split_value[0], 0

    parsed_blendshapes = [parse_blendshape(value) for value in collect_tags('blendshape', collection.all_objects)]
    blendshapes = {name: value for name, value in parsed_blendshapes}

    return BuildMetadata(fbx_scale or FBX_SCALE_UNITS, floor_z, masks, deletes, keeps, uv_tiles, blendshapes)


def parse_uv_tile(tile_str: str | None) -> tuple[int, int]:
    if tile_str is None:
        return 0, 0
    split_str = tile_str.split(',')
    if len(split_str) != 2:
        print(f"invalid UV tile string {tile_str}")
        return 0, 0

    try:
        tile_u = int(split_str[0])
        tile_v = int(split_str[1])
        if tile_u < 0 or tile_v < 0 or tile_u > 3 or tile_v > 3:
            print(f"invalid UV tiles {tile_u},{tile_v}. Tiles must be in the range [0,3]")
            return 0, 0
        else:
            return tile_u, tile_v
    except ValueError:
        print(f"invalid tile UV tile string {tile_str}")
        return 0, 0


def collect_mesh_info(obj: Object, default_mesh_name: str, tags: dict[str, str]) -> MeshInfo:
    logger.debug(f"Collecting mesh info for {obj.name} with tags {format_tags(tags)}")

    submesh: str = tags.get("mesh") or default_mesh_name
    armatures: list[Object] = [m.object for m in obj.modifiers if m.type == 'ARMATURE' and m.object is not None]

    force_armature = tags.get("force_armature")
    if force_armature:
        if force_armature in bpy.data.objects:
            logger.debug(f"  Using forced armature {force_armature}")
            armatures = [bpy.data.objects[force_armature]]
        else:
            logger.error(f"  Forced armature {force_armature} does not exist")
            armatures = []

    uv_tile = parse_uv_tile(tags.get("uv_tile"))
    use_keep = 'use_keep' in tags
    armature_strings = ', '.join(armature.name for armature in armatures)
    logger.debug(f"  Mesh info for {obj.name}: submesh={submesh}, armatures=[{armature_strings}], uv_tile={uv_tile}, use_keep={use_keep}")
    return MeshInfo(original_object=obj, submesh=submesh, armatures=armatures, baked_object=None, uv_tile=uv_tile, use_keep=use_keep)


def collect_meshes(collection: Collection, default_mesh_name: str, inherited_tags: dict[str, str] | None = None) -> \
        list[MeshInfo]:
    if collection.name.endswith(BAKED_SUFFIX):
        logger.debug(f"Ignoring baked collection {collection.name}")
        return []
    override_tags = get_tags(collection) | (inherited_tags or {})
    logger.debug(f"Collecting meshes from {collection.name} (inherited tags: {inherited_tags}, "
                 f"override tags: {override_tags})")
    meshes = [
        collect_mesh_info(obj, default_mesh_name, get_tags(obj) | override_tags)
        for obj in collection.objects
        if obj.type == 'MESH'
    ]
    for child in collection.children:
        meshes += collect_meshes(child, default_mesh_name, override_tags)
    return sorted(meshes, key=lambda info: (info.submesh, info.original_object.name))


def bake_collection(collection: Collection, export_directory: str, debug_halt: str) -> None:
    logger.info(f"Baking collection {collection.name}")
    deselect_all()
    purge_all()

    filepath = os.path.join(export_directory, collection.name) + ".fbx"
    file_name = collection.name.split('/')[-1]
    baked_collection = create_baked_collection(collection)
    build_metadata = collect_build_metadata(collection, filepath)
    meshes = collect_meshes(collection, file_name)
    armatures = list(set(armature for mesh in meshes for armature in mesh.armatures))
    logger.info(f"Found {len(meshes)} meshes with {len(armatures)} armatures")

    for mesh in meshes:
        clone_mesh(build_metadata, baked_collection, mesh)

    cloned_armatures = [clone_armature(obj, baked_collection) for obj in armatures]

    if debug_halt == 'AFTER_CLONE':
        return

    merged_armature = join_armatures(cloned_armatures, baked_collection)

    merged_meshes = merge_meshes(meshes, merged_armature)

    if debug_halt == 'AFTER_MERGE':
        return

    apply_armature_pose(merged_armature)
    apply_export_blendshapes(merged_meshes, build_metadata)

    set_selection([merged_armature])
    merged_armature.location.z -= build_metadata.floor_z
    bpy.ops.object.transform_apply(location=True)

    if len(armatures) > 0:
        export_objects = [merged_armature] + merged_meshes
    else:
        export_objects = merged_meshes
    if debug_halt == 'BEFORE_EXPORT':
        return
    export_mesh(export_objects, build_metadata, filepath)
    cleanup_baked_collection(collection, baked_collection)


def create_baked_collection(collection: Collection) -> Collection:
    name = collection.name + BAKED_SUFFIX
    logger.debug(f"Creating baked collection for {collection.name} (named {name})")
    if name in collection.children:
        baked_collection = collection.children[name]
        logger.debug(f"  Collection {name} already exists, unlinking all objects")
        for obj in list(baked_collection.objects):
            baked_collection.objects.unlink(obj)
        purge_all()
    else:
        logger.debug(f"  Creating new baked collection")
        bpy.ops.collection.create(name=name)
        baked_collection = bpy.data.collections[name]
        baked_collection.use_fake_user = False
        collection.children.link(baked_collection)

    return baked_collection


def cleanup_baked_collection(collection: Collection, baked_collection: Collection) -> None:
    collection.children.unlink(baked_collection)
    purge_all()


def clone_mesh(build_metadata: BuildMetadata, baked_collection: Collection, info: MeshInfo) -> None:
    baked_object: Object = info.original_object.copy()
    baked_object.data = baked_object.data.copy()
    mesh_data: bpy.types.Mesh = baked_object.data
    baked_collection.objects.link(baked_object)

    info.baked_object = baked_object

    set_selection([baked_object])
    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
    logger.info(f'Cloned object {info.original_object.name} -> {baked_object.name}')

    for index, uvmap in enumerate(mesh_data.uv_layers):
        uvmap.name = f"UV{index}"

    if info.uv_tile != (0, 0):
        logger.info(f'Applying uv tile offset {info.uv_tile} to mesh {baked_object.name}')
        for uvmap in mesh_data.uv_layers:
            for uv in uvmap.uv:
                uv.vector.x = uv.vector.x + info.uv_tile[0]
                uv.vector.y = uv.vector.y + info.uv_tile[1]

    tile_groups = {name: tile for name, tile in build_metadata.uv_tiles.items() if name in baked_object.vertex_groups}
    if len(tile_groups) > 0:
        bpy.ops.object.mode_set(mode='EDIT', toggle=False)
        bpy.ops.mesh.select_mode(type='FACE')
        for group_name, tile in tile_groups.items():
            bpy.ops.mesh.select_all(action='DESELECT')
            logger.info(f'Applying group uv tile offset {tile} to mesh {baked_object.name}, group {group_name}')
            baked_object.vertex_groups.active = baked_object.vertex_groups[group_name]
            bpy.ops.object.vertex_group_select()
            bm = bmesh.from_edit_mesh(baked_object.data)
            uv_layer = bm.loops.layers.uv[0]
            for face in bm.faces:
                face = cast(bmesh.types.BMFace, face)
                if face.select:
                    for loop_vert in face.loops:
                        loop_uv = cast(bmesh.types.BMLoopUV, loop_vert[uv_layer])
                        # subtract the global tile since we added that earlier
                        loop_uv.uv.x = loop_uv.uv.x + tile[0] - info.uv_tile[0]
                        loop_uv.uv.y = loop_uv.uv.y + tile[1] - info.uv_tile[1]
            bmesh.update_edit_mesh(baked_object.data)
            bm.free()
        bpy.ops.object.mode_set(mode='OBJECT', toggle=False)

    if mesh_data.shape_keys is not None:
        for shape_key in mesh_data.shape_keys.key_blocks:
            shape_key.value = 0

    baked_object.active_shape_key_index = 0

    for modifier in baked_object.modifiers:
        if modifier.type == 'MASK' or modifier.type == 'ARMATURE':
            logger.debug(f'  Cloned object {info.original_object.name} -> {baked_object.name}')
            bpy.ops.object.modifier_remove(modifier=modifier.name)

    for mask in build_metadata.masks:
        if mask in baked_object.vertex_groups:
            bpy.ops.object.modifier_add(type='MASK')
            baked_object.modifiers[-1].invert_vertex_group = True
            baked_object.modifiers[-1].vertex_group = mask

    delete_groups = [delete for delete in build_metadata.deletes if delete in baked_object.vertex_groups]
    if len(delete_groups) > 0:
        bpy.ops.object.mode_set(mode='EDIT', toggle=False)
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.mesh.select_mode(type='FACE')
        for delete in delete_groups:
            baked_object.vertex_groups.active = baked_object.vertex_groups[delete]
            bpy.ops.object.vertex_group_select()
            bpy.ops.mesh.delete(type='FACE')
        bpy.ops.object.mode_set(mode='OBJECT', toggle=False)

    keep_groups = [keep for keep in build_metadata.keeps if keep in baked_object.vertex_groups] if info.use_keep else []
    if len(keep_groups) > 0:
        bpy.ops.object.mode_set(mode='EDIT', toggle=False)
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.mesh.select_mode(type='FACE')
        for keep in keep_groups:
            baked_object.vertex_groups.active = baked_object.vertex_groups[keep]
            bpy.ops.object.vertex_group_select()
        bpy.ops.mesh.select_all(action='INVERT')
        bpy.ops.mesh.delete(type='FACE')
        bpy.ops.object.mode_set(mode='OBJECT', toggle=False)

    for modifier in baked_object.modifiers:
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def clone_armature(obj: Object, baked_collection: Collection) -> Object:
    cloned_armature = obj.copy()
    cloned_armature.data = cloned_armature.data.copy()
    baked_collection.objects.link(cloned_armature)
    logger.debug(f'Cloned armature {obj.name} -> {cloned_armature.name}')
    return cloned_armature


def join_armatures(armatures: list[Object], baked_collection: Collection) -> Object:
    logger.debug(f'Joining {len(armatures)} armatures')

    def parse_priority(obj: Object):
        if not has_tag(obj, 'merge_priority'):
            return 0
        try:
            return float(get_tag(obj, 'merge_priority'))
        except ValueError:
            return 0

    sorted_armatures = sorted(armatures, key=lambda obj: (-parse_priority(obj), obj.location.z))
    logger.debug(f"  Sorted armatures: [{', '.join(obj.name for obj in sorted_armatures)}]")

    if len(sorted_armatures) > 1:
        logger.debug(f'  Multiple armatures, merging into first armature')
        main_armature = sorted_armatures[0]
        merge_armatures(main_armature, sorted_armatures[1:])
        return bpy.data.objects[main_armature.name]  # re-fetch after the merge
    elif len(sorted_armatures) == 1:
        logger.debug(f'  Single armature, no merge necessary')
        return sorted_armatures[0]
    else:
        # this is needed for CATS merge
        logger.debug(f'  No armatures, generating a synthetic armature')
        bpy.ops.object.armature_add(radius=0.1, align='WORLD', location=(0, 0, 0))
        synthetic_armature = bpy.context.active_object
        synthetic_armature.users_collection[0].objects.unlink(synthetic_armature)
        baked_collection.objects.link(synthetic_armature)
        synthetic_armature.data.bones[0].name = 'Synthetic'
        return synthetic_armature


def merge_meshes(all_meshes: list[MeshInfo], merged_armature: Object) -> list[Object]:
    set_selection([merged_armature] + [m.baked_object for m in all_meshes])
    bpy.ops.object.parent_set(type='OBJECT')
    grouped_meshes: dict[str, list[MeshInfo]] = {
        submesh: list(meshes)
        for submesh, meshes in groupby(all_meshes, key=lambda info: info.submesh)
    }
    logger.info(f"Merging meshes: submeshes={', '.join(grouped_meshes.keys())}")

    merged_meshes: list[Object] = []
    for submesh, meshes in grouped_meshes.items():
        logger.debug(f'  Merging {len(meshes)} meshes into {submesh}')

        if len(meshes) > 1:
            set_selection([m.baked_object for m in meshes])
            bpy.ops.object.join()
            merged_mesh = bpy.context.active_object
        else:
            merged_mesh = meshes[0].baked_object
        merged_mesh.name = submesh
        merged_meshes.append(merged_mesh)

        if any(armature for mesh in meshes for armature in mesh.armatures):
            set_active_object(merged_mesh)
            bpy.ops.object.modifier_add(type='ARMATURE')
            merged_mesh.modifiers[-1].object = merged_armature
        else:
            center = sum([m.original_object.location for m in meshes], start=mathutils.Vector((0, 0, 0))) / len(meshes)
            set_selection([merged_mesh])
            bpy.context.scene.cursor.location = center
            bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    return merged_meshes


def apply_armature_pose(merged_armature: Object) -> None:
    set_selection([merged_armature])
    merged_armature.animation_data_clear()
    bpy.ops.object.mode_set(mode='POSE', toggle=False)
    try:
        bpy.context.scene.armature = merged_armature.name  # cats uses this because... reasons
        bpy.ops.cats_manual.pose_to_rest()
    except AttributeError:
        pass # ignore when cats is not present
    except RuntimeError as e:
        if 'bpy.ops.object.hide_view_clear.poll' not in str(e):
            raise e
    for pose_bone in merged_armature.pose.bones:
        for constraint in pose_bone.constraints:
            pose_bone.constraints.remove(constraint)
    bpy.ops.object.mode_set(mode='OBJECT', toggle=False)
    if 'Armature' in bpy.data.objects:
        bpy.data.objects['Armature'].name = '_Armature'
    merged_armature.name = 'Armature'

def apply_export_blendshapes(merged_meshes: list[Object], build_metadata: BuildMetadata) -> None:
    logger.debug(f'Applying {len(build_metadata.blendshapes)} blendshapes to {len(merged_meshes)} meshes')
    for obj in merged_meshes:
        if obj.type == 'MESH':
            mesh_data = cast(bpy.types.Mesh, obj.data)
            if mesh_data.shape_keys is not None:
                for name, value in build_metadata.blendshapes.items():
                    if name in mesh_data.shape_keys.key_blocks:
                        mesh_data.shape_keys.key_blocks[name].value = value

def export_mesh(objects: list[Object], build_metadata: BuildMetadata, filepath: str) -> None:
    set_selection(objects)

    filedir = os.path.dirname(filepath)
    os.makedirs(filedir, exist_ok=True)

    bpy.ops.export_scene.fbx(
        filepath=filepath,
        check_existing=False,
        use_selection=True,
        apply_scale_options=build_metadata.fbx_scale,
    )
