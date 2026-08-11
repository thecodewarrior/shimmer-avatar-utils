import bpy
from bpy.utils import register_class, unregister_class

from .CollectionProps import ShimmerCollectionExportPanel
from .UtilsPanel import ExportDirectoryFileSelector, ExportCollectionsPanel, OtherPanel

classes = [
    ShimmerCollectionExportPanel,

    ExportDirectoryFileSelector,
    ExportCollectionsPanel,
    OtherPanel,
]


def register_ui():
    for cls in classes:
        register_class(cls)


def unregister_ui():
    for cls in reversed(classes):
        unregister_class(cls)
