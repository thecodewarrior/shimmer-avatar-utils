from .data import register_data, unregister_data
from .operators import register_operators, unregister_operators
from .ui import register_ui, unregister_ui

def register():
    register_data()
    register_operators()
    register_ui()


def unregister():
    unregister_ui()
    unregister_operators()
    unregister_data()

