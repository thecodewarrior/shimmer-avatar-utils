import os
import logging
from itertools import groupby
from typing import Literal, cast, Iterable, Iterator, NamedTuple

import bpy
import bmesh
import mathutils
from dataclasses import dataclass, field

from bpy.types import Collection, Object, ArmatureModifier, Mesh

from . import deselect_all, set_selection, merge_armatures, purge_all, set_active_object
from .tags import parse_tags, find_tag, collect_tags, Tag

logger = logging.getLogger('shimmer.bake_collections_v2')
FbxScaleType = Literal["FBX_SCALE_NONE", "FBX_SCALE_UNITS", "FBX_SCALE_CUSTOM", "FBX_SCALE_ALL"]
FBX_SCALE_UNITS: FbxScaleType = "FBX_SCALE_UNITS"
FBX_SCALE_NONE: FbxScaleType = "FBX_SCALE_NONE"
BAKED_SUFFIX = ' baked'


@dataclass
class BuildMetadata:
    fbx_scale: FbxScaleType
    floor_z: float
    blendshapes: dict[str, float]


class UVTile(NamedTuple):
    u: int
    v: int


@dataclass
class MeshMetadata:
    submesh: str
    mask_groups: set[str] = field(default_factory=set)
    delete_groups: set[str] = field(default_factory=set)
    keep_groups: set[str] = field(default_factory=set)
    main_tile: UVTile = field(default_factory=lambda: UVTile(u=0, v=0))
    group_tiles: dict[str, UVTile] = field(default_factory=dict)
    force_armature: bpy.types.Object | None = field(default=None)

    def add_tag(self, tag: Tag) -> None:
        def parse_uv_tile(row_str: str, col_str: str) -> UVTile:
            row_int = int(row_str)
            col_int = int(col_str)
            if row_int < 0 or col_int < 0 or row_int > 3 or col_int > 3:
                raise RuntimeError(f"Invalid UV tile {row_int},{col_int}. Tile indices must be in the range [0,3]")
            else:
                return UVTile(u=col_int, v=row_int)

        try:
            if tag.name == 'mask':
                group, = tag
                self.mask_groups.add(group)
            elif tag.name == 'delete':
                group, = tag
                self.delete_groups.add(group)
            elif tag.name == 'keep':
                group, = tag
                self.keep_groups.add(group)
            elif tag.name == 'uv_tile':
                row, col = tag
                self.main_tile = parse_uv_tile(row, col)
            elif tag.name == 'group_tile':
                name, row, col = tag
                self.group_tiles[name] = parse_uv_tile(row, col)
            elif tag.name == 'force_armature':
                name, = tag
                if name in bpy.data.objects:
                    self.force_armature = bpy.data.objects[name]
                else:
                    raise RuntimeError(f"Armature {name} does not exist")
            elif tag.name == 'mesh':
                name, = tag
                self.submesh = name
        except RuntimeError as e:
            logger.error(f"Error parsing tag {tag}", e)

    def add_tags(self, tags: Iterable[Tag] | Iterator[Tag]):
        for tag in tags:
            self.add_tag(tag)

    def clone(self) -> 'MeshMetadata':
        return MeshMetadata(
            submesh=self.submesh,
            mask_groups=set(self.mask_groups),
            delete_groups=set(self.delete_groups),
            keep_groups=set(self.keep_groups),
            main_tile=self.main_tile,
            group_tiles=dict(self.group_tiles),
            force_armature=self.force_armature,
        )


@dataclass
class MeshInfo:
    original_object: Object
    baked_object: Object | None
    armatures: list[Object]
    metadata: MeshMetadata


def collect_build_metadata(collection: Collection, filepath: str) -> BuildMetadata:
    logger.info("Collecting build metadata")
    fbx_scale: FbxScaleType | None = None
    blendshapes: dict[str, float] = {}
    floor_z = 0

    for tag, obj in collect_tags(collection.all_objects):
        try:
            if tag.name == 'blendshape':
                name, weight = tag
                blendshapes[name] = max(0, min(1, float(weight)))
            elif tag.name == 'floor':
                floor_z = max(floor_z, obj.location.z)
            elif tag.name == 'fbx.unit':
                unit, = tag
                if unit == 'meter':
                    fbx_scale = FBX_SCALE_UNITS
                elif unit == 'cm':
                    fbx_scale = FBX_SCALE_NONE
        except RuntimeError as e:
            logger.error(f"Error parsing tag {tag}", e)

    # add the fbx scale if missing
    if fbx_scale is None:
        logger.debug("  No scale tagged object, adding one")
        if os.path.exists(filepath):
            logger.debug("    Output file exists, using centimeter tag")
            marker_name = '[fbx.unit:cm]'
            fbx_scale = FBX_SCALE_NONE
        else:
            logger.debug("    Output file does not exist, using meter tag")
            marker_name = '[fbx.unit:meter]'
            fbx_scale = FBX_SCALE_UNITS
        if marker_name not in bpy.data.objects:
            logger.debug("    Existing marker object not found, creating a new one")
            bpy.ops.object.add(type='EMPTY')
            new_marker = bpy.context.active_object
            new_marker.name = marker_name
            new_marker.users_collection[0].objects.unlink(new_marker)
        collection.objects.link(bpy.data.objects[marker_name])

    return BuildMetadata(fbx_scale or FBX_SCALE_UNITS, floor_z, blendshapes)


def collect_mesh_info(obj: Object, collection_metadata: MeshMetadata) -> MeshInfo:
    logger.debug(f"Collecting mesh info for {obj.name}")
    mesh_metadata = collection_metadata.clone()
    mesh_metadata.add_tags(parse_tags(obj))

    armatures: list[Object]
    if mesh_metadata.force_armature is not None:
        armatures = [mesh_metadata.force_armature]
    else:
        armatures = [m.object for m in obj.modifiers if m.type == 'ARMATURE' and m.object is not None]

    return MeshInfo(
        original_object=obj,
        baked_object=None,
        armatures=armatures,
        metadata=mesh_metadata,
    )


def collect_meshes(collection: Collection, parent_metadata: MeshMetadata) -> list[MeshInfo]:
    if collection.name.endswith(BAKED_SUFFIX):
        logger.debug(f"Ignoring baked collection {collection.name}")
        return []

    logger.debug(f"Collecting meshes from {collection.name}")
    collection_metadata = parent_metadata.clone()
    collection_metadata.add_tags(parse_tags(collection))
    collection_metadata.add_tags(tag for tag, obj in collect_tags(obj for obj in collection.objects if obj.type == 'EMPTY'))
    meshes = [collect_mesh_info(obj, collection_metadata) for obj in collection.objects if obj.type == 'MESH']
    for child in collection.children:
        meshes += collect_meshes(child, collection_metadata)
    return sorted(meshes, key=lambda info: (info.metadata.submesh, info.original_object.name))


def bake_collection(collection: Collection, export_directory: str, debug_halt: str) -> None:
    logger.info(f"Baking collection {collection.name}")
    deselect_all()
    purge_all()

    filepath = os.path.join(export_directory, collection.name) + ".fbx"
    file_name = collection.name.split('/')[-1]
    baked_collection = create_baked_collection(collection)
    build_metadata = collect_build_metadata(collection, filepath)
    meshes = collect_meshes(collection, MeshMetadata(submesh=file_name))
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
    metadata = info.metadata

    for index, uvmap in enumerate(mesh_data.uv_layers):
        uvmap.name = f"UV{index}"

    if metadata.main_tile.u != 0 or metadata.main_tile.v != 0:
        logger.info(f'Applying uv tile offset {metadata.main_tile} to mesh {baked_object.name}')
        for uvmap in mesh_data.uv_layers:
            for uv in uvmap.uv:
                uv.vector.x = uv.vector.x + metadata.main_tile.u
                uv.vector.y = uv.vector.y + metadata.main_tile.v

    tile_groups = {name: tile for name, tile in metadata.group_tiles.items() if name in baked_object.vertex_groups}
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
                        loop_uv.uv.x = loop_uv.uv.x + tile.u - metadata.main_tile.u
                        loop_uv.uv.y = loop_uv.uv.y + tile.v - metadata.main_tile.v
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

    for mask in metadata.mask_groups:
        if mask in baked_object.vertex_groups:
            bpy.ops.object.modifier_add(type='MASK')
            baked_object.modifiers[-1].invert_vertex_group = True
            baked_object.modifiers[-1].vertex_group = mask

    delete_groups = [delete for delete in metadata.delete_groups if delete in baked_object.vertex_groups]
    if len(delete_groups) > 0:
        bpy.ops.object.mode_set(mode='EDIT', toggle=False)
        bpy.ops.mesh.reveal()
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.mesh.select_mode(type='FACE')
        for delete in delete_groups:
            baked_object.vertex_groups.active = baked_object.vertex_groups[delete]
            bpy.ops.object.vertex_group_select()
            bpy.ops.mesh.delete(type='FACE')
        bpy.ops.object.mode_set(mode='OBJECT', toggle=False)

    keep_groups = [keep for keep in metadata.keep_groups if keep in baked_object.vertex_groups]
    if len(keep_groups) > 0:
        bpy.ops.object.mode_set(mode='EDIT', toggle=False)
        bpy.ops.mesh.reveal()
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
        tag = find_tag(obj, 'merge_priority')
        if tag is None:
            return 1000000
        try:
            return float(tag[0])
        except ValueError:
            return 1000000

    sorted_armatures = sorted(armatures, key=lambda obj: (parse_priority(obj), obj.location.z))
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
        for submesh, meshes in groupby(all_meshes, key=lambda info: info.metadata.submesh)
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
        pass  # ignore when cats is not present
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
