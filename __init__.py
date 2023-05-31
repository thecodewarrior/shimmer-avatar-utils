import bpy

from .operators.CreateBoneMesh import CreateBoneMeshOperator
from .operators.ExportCollections import ExportCollectionsOperator
from .operators.FixBones import FixBonesOperator
from .operators.RemoveEmptyGroups import RemoveEmptyGroupsOperator
from .scene_data import BoneMappingItem, CodeUtilsData
from .ui.UtilsPanel import ExportDirectoryFileSelector, ExportCollectionsPanel, OtherPanel

bl_info = {
    "name": "Code's Utils",
    "author": "thecodewarrior",
    "description": "",
    "blender": (3, 2, 0),
    "location": "View3D",
    "warning": "",
    "category": "Generic"
}

classes = [
    ExportCollectionsPanel,
    ExportDirectoryFileSelector,
    OtherPanel,

    ExportCollectionsOperator,
    CreateBoneMeshOperator,
    FixBonesOperator,
    RemoveEmptyGroupsOperator,

    BoneMappingItem,
    CodeUtilsData,
]


def register():
    from bpy.utils import register_class
    for cls in classes:
        register_class(cls)
    bpy.types.Scene.code_utils_data = bpy.props.PointerProperty(type=CodeUtilsData)


def unregister():
    from bpy.utils import unregister_class
    for cls in reversed(classes):
        unregister_class(cls)
    del bpy.types.Scene.code_utils_data


if __name__ == "__main__":
    register()
