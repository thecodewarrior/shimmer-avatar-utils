from bpy.utils import register_class, unregister_class

from .RemoveEmptyShapeKeys import RemoveEmptyShapeKeysOperator
from .SplitArmatureWithParents import SplitArmatureWithParents
from .CreateBoneMesh import CreateBoneMeshOperator
from .CreateCopyConstraints import CreateCopyConstraintsOperator
from .ExportCollections import ExportCollectionsOperator
from .FixBones import FixBonesOperator
from .RemoveEmptyGroups import RemoveEmptyGroupsOperator
from .SortExportCollections import SortExportCollectionsOperator
from .UpdateTagConvention import UpdateTagConvention

classes = [
    ExportCollectionsOperator,
    CreateBoneMeshOperator,
    FixBonesOperator,
    RemoveEmptyGroupsOperator,
    CreateCopyConstraintsOperator,
    SplitArmatureWithParents,
    RemoveEmptyShapeKeysOperator,
    SortExportCollectionsOperator,
    UpdateTagConvention,
]

def register_operators():
    for cls in classes:
        register_class(cls)

def unregister_operators():
    for cls in reversed(classes):
        unregister_class(cls)
