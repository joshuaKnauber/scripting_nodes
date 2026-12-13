"""The live add-on unticked in Preferences > Add-ons, then the graph rebuilds
(same graph as preferences_in_header.py): the add-on is back, the header
draws the field with the preferences' value, no error on the nodes."""

import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preferences_in_header  # noqa: E402

LAYOUT = "split"
UI_SCALE = 1.25


def setup():
    return preferences_in_header.setup()


def after(context):
    import helpers

    runtime = helpers.sn("src.core.runtime")
    module = runtime.loaded_module()
    bpy.ops.preferences.addon_disable(module=module)
    print("SCENARIO unticked: loaded", runtime.is_loaded(module))
    for tree in bpy.data.node_groups:
        for node in tree.nodes:
            if hasattr(node, "mark_dirty"):
                node.mark_dirty()
    helpers.sn("src.core.scheduler").request_full()
    helpers.flush()
    print("SCENARIO rebuilt: loaded", runtime.is_loaded(module))
    preferences_in_header.after(context)
