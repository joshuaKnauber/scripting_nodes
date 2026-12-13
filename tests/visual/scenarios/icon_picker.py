"""The icon picker popup open on a Label node's Icon socket: a search field,
the grid of all icons (Mesh Monkey marked as picked), pages, No Icon. The
sidebar's Node tab shows the same socket."""

import bpy
import helpers

SIDEBAR_TAB = "Node"


def setup():
    tree = helpers.new_tree("Icons")
    panel = helpers.add_node(tree, "SNA_Node_Panel", (-250, 0))
    label = helpers.add_node(tree, "SNA_Node_Label", (50, 0))
    helpers.link(tree, panel.outputs["body"], label.inputs[0])
    label.inputs["icon"].value = "MESH_MONKEY"
    for node in tree.nodes:
        node.select = node is label
    tree.nodes.active = label
    return tree


def after(context):
    window = context.window_manager.windows[0]
    area = max(
        (a for a in window.screen.areas if a.type == "NODE_EDITOR"),
        key=lambda a: a.width * a.height,
    )
    region = next(r for r in area.regions if r.type == "WINDOW")
    socket = area.spaces.active.node_tree.nodes["Label"].inputs["icon"]

    def open_picker():
        # what the socket's button passes (lib/icons.draw_icon_picker)
        with context.temp_override(
            window=window, area=area, region=region, sna_icon_owner=socket
        ):
            bpy.ops.sna.pick_icon("INVOKE_DEFAULT", prop_name="value")

    bpy.app.timers.register(open_picker, first_interval=1.5)
