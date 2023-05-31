
def fix_bones(obj, mapping):
    if obj.type == 'MESH':
        groups = obj.vertex_groups

        for source_name, dest_name in mapping.items():
            if source_name in groups:
                source = groups[source_name]
                
                dest_name = dest_name[1:] if dest_name.startswith('+') else dest_name
                dest = groups[dest_name] if dest_name in groups else groups.new(name=dest_name)
                for vertex in obj.data.vertices:
                    if any(g.group == source.index for g in vertex.groups):
                        dest.add([vertex.index], source.weight(vertex.index), 'ADD')
                groups.remove(source)
    elif obj.type == 'ARMATURE':
        for source_name, dest_name in mapping.items():
            if source_name in obj.data.bones and dest_name not in obj.data.bones and not dest_name.startswith('+'):
                obj.data.bones[source_name].name = dest_name