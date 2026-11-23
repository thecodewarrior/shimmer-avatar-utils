import bpy

class RemoveEmptyShapeKeysOperator(bpy.types.Operator):
    """Remove shape keys that alter no vertices"""
    bl_idname = "shimmer_utils.remove_empty_shapekeys"
    bl_label = "Remove Empty Shape Keys"

    @classmethod
    def poll(cls, context):
        return (
                context.object is not None
                and context.object.type == 'MESH'
                and context.object.data.shape_keys is not None
        )

    def execute(self, context):
        mesh_data: bpy.types.Mesh = context.object.data

        delete_keys: list[bpy.types.ShapeKey] = []
        for n, shape_key in enumerate(mesh_data.shape_keys.key_blocks):
            if n == 0:
                continue
            if all(mesh_data.vertices[i].co == point.co for i, point in enumerate(shape_key.points)):
                delete_keys.append(shape_key)

        for shape_key in delete_keys:
            context.object.shape_key_remove(shape_key)
        return {'FINISHED'}
