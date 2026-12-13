# Shimmer's Avatar Utils

This project is a collection of utilities I've built up over the years as I've worked on my VRChat avatars. It is 
focused on my workflow, which involves using Blender as the source of truth, exporting full merged outfit+body meshes 
as a single FBX, allowing per-outfit optimizations and geometry culling.

# Features

All functions are accessible through the `Shimmer` section of the viewport sidebar.

## Export Collections

<img src="./readme_assets/collections.png" alt="collections example">

After configuring the export root directory, create a collection named `export`. Each child collection of that will 
be given an export button, with the collection name corresponding with the relative path of the output FBX. 

By default, export collections will merge all the contained meshes, as well as merging same-named bones in their 
armatures. (Note: you can put meshes into multiple collections using Ctrl+drag.) 

The export behavior is configurable using a large collection of specially-formatted "tags", which can be added to the 
names of objects or collections:

### Global

These apply to the entire export, and should be specified as named empties

- `[fbx.unit:meter]`/`[fbx.unit:cm]` empties that define the export units. These are automatically added during the
  first export if absent (`cm` if the export file already exists or `meter` otherwise)
- `[floor]` an empty that will offset the entire model so the empty is at y=0, useful for fixing the floor height.
  Alternatively this can be achieved in Unity at build time using [imscaler](https://github.com/kittynXR/imscaler).
- `[blendshape:name:1]` sets the default value for the given blendshape in the export. All other blendshapes will be
  forced to a weight of zero

### Armatures

- `[merge_priority:0]` defines merge order (ascending). set this on your main armature to avoid issues

### Meshes (inherited)

Mesh tags can be placed on the mesh, on the collection containing the mesh (inherited), or on an empty inside the
collection (also inherited)

- `[mesh:Foo]` merges the given mesh into an output mesh named `Foo`
- `[force_armature:object_name]` forces the object to use the specified armature (useful for setting an armature on an
  object without one, or reassigning the armature if needed)
- `[uv_tile:0:0]` moves the object's UVs to the specified UV tile row/column. Useful for UV tile discard/dissolve in shaders
- `[group_tile:vertex_group:0:0]` offsets faces in the given vertex group onto the given UV tile row/column
- `[mask:vertex_group]` creates a mask modifier with the given vertex group (prefer delete over this as this
  doesn't work with blendshapes)
- `[delete:vertex_group]` deletes faces in the given vertex group (as defined by selecting the group with the viewport faces mode)
- `[keep:vertex_group]` inverse of `[delete]`, keeps only the specified vertex groups

## Utils

### Remove Empty Groups

Removes empty vertex groups from the selected object.

### Remove Empty Shape Keys

Removes shape keys that modify no vertices.

### Create Copy Constraints

Takes two or more armatures and adds copy constraints for any bones present in both armatures. For example:

```
Armature 1
  Hips
    Spine
      Chest
        Head
Armature 2
  Head
    Hair Root
      ...
```

Selecting both armatures, with `Armature 1` as the active object, running `Create Copy Constraints` will create a copy
transforms constraint on the `Head` bone in `Armature 2` so it tracks the corresponding bone in `Armature 1`.

### Split Armature with Parents

Splits a section of an armature into a separate armature, duplicating the immediate parents of the split segment,
specifically to allow [Export Collections](#export-collections) to re-merge the armatures later.

To do this, open your armature in edit mode and select the root bones of the sub-armature you want to split off, then
click `Split Armature with Parents`. The operation will not automatically add armature modifiers for the newly created
armature, that will have to be done manually.

### Update Tag Convention

Older versions of this extension used a slightly different syntax for export tags (`[mesh=Foo]` instead of `[mesh:Foo]`),
so this will automatically update them.

### Add Marker Empty

I got tired of having to scale down empties when adding a marker, so this just creates an empty at 0,0,0 with a radius 
of 0.1. That's it.

---

AI disclosure: AI was not used in the creation of this project, with the sole exception of the GitHub Actions workflow.
