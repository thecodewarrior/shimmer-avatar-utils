import bpy
from bpy.utils import register_class, unregister_class

from .collection_data import ShimmerCollectionExportData, DeleteGroupProperties
from .scene_data import BoneMappingItem, ShimmerData

classes = [
    DeleteGroupProperties,
    ShimmerCollectionExportData,

    BoneMappingItem,
    ShimmerData,
]


def register_data():
    for cls in classes:
        register_class(cls)
    bpy.types.Scene.shimmer_utils_data = bpy.props.PointerProperty(type=ShimmerData)
    bpy.types.Collection.shimmer_export_data = bpy.props.PointerProperty(type=ShimmerCollectionExportData)
    pass


def unregister_data():
    for cls in reversed(classes):
        unregister_class(cls)
    del bpy.types.Scene.shimmer_utils_data
    del bpy.types.Collection.shimmer_export_data


def get_shimmer_scene_data(scene: bpy.types.Scene) -> bpy.types.AnyType:
    return scene.shimmer_utils_data


def get_collection_export_data(collection: bpy.types.Collection) -> bpy.types.AnyType:
    return collection.shimmer_export_data
