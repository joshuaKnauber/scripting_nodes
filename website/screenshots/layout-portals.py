"""Portals in a panel graph: the panel's Draw flow and a text travel through
portals to the labels drawing them, without links across the tree."""

import bpy
import helpers

AREA_ONLY = True
WINDOW_SIZE = (1000, 480)

IN, OUT = "SNA_Node_PortalIn", "SNA_Node_PortalOut"


def setup():
    bpy.context.scene.sna.addon.addon_name = "Object Tools"
    tree = helpers.new_tree("Object Tools")
    panel = helpers.add_node(tree, "SNA_Node_Panel", (-640, 120))
    panel.inputs["Label"].value = "Object Tools"
    text = helpers.add_node(tree, "SNA_Node_String", (-640, -80))
    text.value = "Select a mesh"

    body = helpers.add_node(tree, IN, (-440, 103))
    body.label = "Panel Body"
    helpers.link(tree, panel.outputs["Draw"], body.inputs[0])
    hint = helpers.add_node(tree, IN, (-440, -75))
    hint.label = "Hint"
    helpers.link(tree, text.outputs[0], hint.inputs[0])

    body_out = helpers.add_node(tree, OUT, (-150, 93))
    helpers.point(body_out, "portal", body)
    hint_out = helpers.add_node(tree, OUT, (-150, 15))
    helpers.point(hint_out, "portal", hint)
    helpers.flush()

    label = helpers.add_node(tree, "SNA_Node_Label", (10, 120))
    helpers.link(tree, body_out.outputs[0], label.inputs[0])
    helpers.link(tree, hint_out.outputs[0], label.inputs["text"])
    for node in tree.nodes:
        node.select = False
    helpers.flush()
    return tree


def after(context):
    for area in context.window_manager.windows[0].screen.areas:
        if area.type == "NODE_EDITOR":
            area.spaces.active.show_region_ui = False
