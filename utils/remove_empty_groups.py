import bpy

from dataclasses import dataclass


@dataclass
class GroupInfo:
    group: bpy.types.VertexGroup
    name: str
    count: int


def remove_empty_groups(obj: bpy.types.Object):
    mesh_data: bpy.types.Mesh = obj.data

    group_counts = {group.index: GroupInfo(group, group.name, 0) for group in obj.vertex_groups}
    named = {info.name: info for info in group_counts.values()}

    for vertex in mesh_data.vertices:
        total_weight = sum(group.weight for group in vertex.groups)
        for group_element in vertex.groups:
            if group_element.group in group_counts and (group_element.weight / total_weight) > 0.01:
                group_counts[group_element.group].count += 1

    print('\n'.join(f'{key}: {value}' for key, value in group_counts.items()))

    for name, info in named.items():
        if name.endswith('_L'):
            mirror_name = name[0:-2] + '_R'
        elif name.endswith('_R'):
            mirror_name = name[0:-2] + '_L'
        elif name.endswith('.L'):
            mirror_name = name[0:-2] + '.R'
        elif name.endswith('.R'):
            mirror_name = name[0:-2] + '.L'
        else:
            mirror_name = name
        if mirror_name in named:
            info.count = max(info.count, named[mirror_name].count)
            named[mirror_name].count = info.count

    for index, info in group_counts.items():
        if info.count == 0:
            obj.vertex_groups.remove(info.group)
