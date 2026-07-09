import bpy

from .operators.CreateBoneMesh import CreateBoneMeshOperator
from .operators.ExportCollections import ExportCollectionsOperator
from .operators.FixBones import FixBonesOperator
from .operators.RemoveEmptyGroups import RemoveEmptyGroupsOperator
from .utils.scene_data import BoneMappingItem, ShimmerData
from .ui.UtilsPanel import ExportDirectoryFileSelector, ExportCollectionsPanel, OtherPanel

classes = [
    ExportCollectionsPanel,
    ExportDirectoryFileSelector,
    OtherPanel,

    ExportCollectionsOperator,
    CreateBoneMeshOperator,
    FixBonesOperator,
    RemoveEmptyGroupsOperator,

    BoneMappingItem,
    ShimmerData,
]


def register():
    from bpy.utils import register_class
    for cls in classes:
        register_class(cls)
    bpy.types.Scene.code_utils_data = bpy.props.PointerProperty(type=ShimmerData)


def unregister():
    from bpy.utils import unregister_class
    for cls in reversed(classes):
        unregister_class(cls)
    del bpy.types.Scene.code_utils_data

