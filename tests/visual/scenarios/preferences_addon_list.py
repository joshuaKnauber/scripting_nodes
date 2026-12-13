"""The live add-on in Preferences > Add-ons, while it is loaded (same graph as
preferences_in_header.py): is it listed, enabled, do its preferences draw?"""

import os
import sys

import addon_utils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preferences_in_header  # noqa: E402

UI_SCALE = 1.25


def setup():
    import helpers

    tree = preferences_in_header.setup()
    # the preferences draw the property too
    prefs = next(n for n in tree.nodes if n.bl_idname == "SNA_Node_Preferences")
    field = helpers.add_node(tree, "SNA_Node_NumberField", (-100, 200))
    helpers.link(tree, prefs.outputs["Draw"], field.inputs[0])
    helpers.pick_property(field, prefs.properties[0])
    # no node editor: the biggest area turns into the Preferences editor


def after(context):
    import helpers

    module = helpers.sn("src.core.runtime").loaded_module()
    print("SCENARIO listed:", module in context.preferences.addons)
    names = [m.__name__ for m in addon_utils.modules(refresh=False)]
    print("SCENARIO in addon_utils.modules:", module in names)
    for mod in addon_utils.modules(refresh=False):
        if mod.__name__ == module:
            addon_utils.module_bl_info(mod)["show_expanded"] = True
    wm = context.window_manager
    for attr in ("addon_search", "extension_search"):
        if hasattr(wm, attr):
            setattr(wm, attr, "Header Prefs")
    print("SCENARIO extensions UI:", hasattr(wm, "extension_search"))
    window = context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    area.type = "PREFERENCES"
    context.preferences.active_section = "ADDONS"
