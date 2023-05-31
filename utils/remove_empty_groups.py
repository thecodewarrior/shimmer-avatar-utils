import bpy

from dataclasses import dataclass


@dataclass
class GroupInfo:
    """Class for keeping track of an item in inventory."""
    group: bpy.types.VertexGroup
    name: str
    count: int


def remove_empty_groups(obj):
    groups = obj.vertex_groups

    vertex_counts = {group.index: GroupInfo(group, group.name, 0) for group in obj.vertex_groups}
    named = {info.name: info for info in vertex_counts.values()}

    for vertex in obj.data.vertices:
        for group in vertex.groups:
            if group.group in vertex_counts:
                vertex_counts[group.group].count += 1

    print('\n'.join(f'{key}: {value}' for key, value in vertex_counts.items()))

    for name, info in named.items():
        if name.endswith('_L'):
            mirror_name = name[0:-2] + '_R'
        elif name.endswith('_R'):
            mirror_name = name[0:-2] + '_L'
        else:
            mirror_name = name
        if mirror_name in named:
            info.count = max(info.count, named[mirror_name].count)
            named[mirror_name].count = info.count

    for index, info in vertex_counts.items():
        if info.count == 0:
            obj.vertex_groups.remove(info.group)
