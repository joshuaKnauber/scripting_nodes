"""Keeps the live add-ons out of the saved user preferences (core/runtime.py
lists them in `preferences.addons` while they're loaded)."""

import bpy
from bpy.app.handlers import persistent

from ...core import runtime


@persistent
def on_exit_pre(*args):
    # runs before Blender saves the user preferences on quit
    runtime.unlist_all()


def _unload_stale():
    runtime.unload_stale()
    return None


def _exit_handlers():
    # Blender 5.0 has no exit_pre: there a saved entry is removed again at the
    # next start (runtime.unload_stale)
    return getattr(bpy.app.handlers, "exit_pre", None)


def register():
    handlers = _exit_handlers()
    if handlers is not None:
        handlers.append(on_exit_pre)
    # Enabled in a running Blender: add-ons it saved earlier may be loaded.
    # At startup this runs after Blender went through its add-on list (load
    # post does it too, earlier: on_file_load.py).
    bpy.app.timers.register(_unload_stale, first_interval=0.0)


def unregister():
    handlers = _exit_handlers()
    if handlers is not None and on_exit_pre in handlers:
        handlers.remove(on_exit_pre)
    if bpy.app.timers.is_registered(_unload_stale):
        bpy.app.timers.unregister(_unload_stale)
    runtime.unload_all()
