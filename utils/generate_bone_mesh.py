import bpy
from mathutils import Matrix, Vector
import typing

from . import set_selection

prototype_vertices: list[Vector] = [
    Vector((-0.1, 0.1,  0.1, 1)),
    Vector((0.1, 0.1,  0.1, 1)),
    Vector((-0.1, 0.1, -0.1, 1)),
    Vector((0.1, 0.1, -0.1, 1)),
    Vector((0.0, 0.0,  0.0, 1)),
    Vector((0.0, 1.0,  0.0, 1)),
]
prototype_faces: list[tuple[int, int, int]] = [
    (0, 4, 1),
    (2, 5, 3),
    (2, 3, 4),
    (3, 1, 4),
    (4, 0, 2),
    (1, 5, 0),
    (3, 5, 1),
    (0, 5, 2),
]


def generate_bone(bone: bpy.types.Bone, vertices: list[Vector], faces: list[tuple[int, int, int]],
                  groups: dict[str, list[int]]):
    base_index = len(vertices)
    matrix = bone.matrix_local @ Matrix.Scale(bone.length, 4)
    vertices.extend((matrix @ v).xyz for v in prototype_vertices)
    faces.extend((f[0] + base_index, f[1] + base_index, f[2] + base_index) for f in prototype_faces)
    groups[bone.name] = list(range(base_index, len(vertices)))


def generate_bone_mesh(collection: bpy.types.Collection, name: str, armature: bpy.types.Object):
    vertices = []
    faces = []
    groups = {}
    for bone in armature.data.bones:
        generate_bone(bone, vertices, faces, groups)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.validate()
    obj = bpy.data.objects.new(name, mesh)
    for name, verts in groups.items():
        group = obj.vertex_groups.new(name=name)
        group.add(verts, 1, 'REPLACE')
    collection.objects.link(obj)
    obj.matrix_world = armature.matrix_world
    set_selection([armature, obj])
    bpy.ops.object.parent_set(type='ARMATURE')
    set_selection([obj])
    return obj