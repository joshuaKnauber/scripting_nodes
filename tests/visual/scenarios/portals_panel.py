"""Portals in a panel graph: the panel's Draw flow and a text value travel
through portals to the labels drawing them."""

import bpy
import helpers

AREA_ONLY = True
UI_SCALE = 1.25

IN, OUT = "SNA_Node_PortalIn", "SNA_Node_PortalOut"


def setup():
    bpy.context.scene.sna.addon.addon_name = "Portal Demo"
    tree = helpers.new_tree("Interface")
    panel = helpers.add_node(tree, "SNA_Node_Panel", (-700, 150))
    panel.inputs["Label"].value = "Portals"
    text = helpers.add_node(tree, "SNA_Node_String", (-700, -250))
    text.value = "Hello through a portal"

    draw_in = helpers.add_node(tree, IN, (-420, 120))
    draw_in.label = "Panel Body"
    helpers.link(tree, panel.outputs["Draw"], draw_in.inputs[0])
    text_in = helpers.add_node(tree, IN, (-420, -250))
    helpers.link(tree, text.outputs[0], text_in.inputs[0])

    draw_out = helpers.add_node(tree, OUT, (0, 150))
    helpers.point(draw_out, "portal", draw_in)
    text_out = helpers.add_node(tree, OUT, (0, -60))
    helpers.point(text_out, "portal", text_in)
    second_out = helpers.add_node(tree, OUT, (250, -260))
    helpers.point(second_out, "portal", text_in)
    helpers.flush()

    first = helpers.add_node(tree, "SNA_Node_Label", (250, 150))
    second = helpers.add_node(tree, "SNA_Node_Label", (500, 150))
    helpers.link(tree, draw_out.outputs[0], first.inputs[0])
    helpers.link(tree, text_out.outputs[0], first.inputs["text"])
    helpers.link(tree, first.outputs[0], second.inputs[0])
    helpers.link(tree, second_out.outputs[0], second.inputs["text"])
    for node in tree.nodes:
        node.select = False
    helpers.flush()
    return tree


def after(context):
    # the sidebar would cover the nodes on the right
    for area in context.window.screen.areas:
        if area.type == "NODE_EDITOR":
            area.spaces.active.show_region_ui = False
