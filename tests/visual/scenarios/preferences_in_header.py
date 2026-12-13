"""A Preferences node's property drawn outside the preferences: Add to Header
(3D Viewport header, at the start) -> Number Field picking the preferences
property. The field shows up in the viewport's header, no error on the node.

The value is set to 7 after loading, so the header shows the add-on's real
preferences (default 2) and not a stand-in."""

import bpy
import helpers

LAYOUT = "split"
UI_SCALE = 1.25


def setup():
    bpy.context.scene.sna.addon.addon_name = "Header Prefs"
    tree = helpers.new_tree("Interface")
    prefs = helpers.add_node(tree, "SNA_Node_Preferences", (-450, 200))
    prop = helpers.add_property("Amount", "INTEGER", owner=prefs, default_int=2)
    header = helpers.add_node(tree, "SNA_Node_AddToHeader", (-450, -150))
    header.target = "VIEW3D_HT_header"
    header.position = "prepend"
    field = helpers.add_node(tree, "SNA_Node_NumberField", (-100, -150))
    helpers.link(tree, header.outputs[0], field.inputs[0])
    helpers.pick_property(field, prop)
    return tree


def after(context):
    # room for the nodes: no sidebars (the node editor's would cover them)
    for area in context.window_manager.windows[0].screen.areas:
        if area.type in {"NODE_EDITOR", "VIEW_3D"}:
            area.spaces.active.show_region_ui = False
    errors = helpers.sn("src.core.errors")
    module = helpers.sn("src.core.runtime").loaded_module()
    print("SCENARIO loaded module:", module)
    print("SCENARIO listed:", module in context.preferences.addons)
    if module in context.preferences.addons:
        context.preferences.addons[module].preferences.amount = 7
    for tree in bpy.data.node_groups:
        for node in tree.nodes:
            print("SCENARIO node", node.bl_idname, errors.node_message(node.id))
