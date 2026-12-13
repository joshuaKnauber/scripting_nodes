"""A small graph with long links, before Portal Link (see portal_link_after)."""

import helpers

AREA_ONLY = True


def build():
    tree = helpers.new_tree("Tools")
    trigger = helpers.add_node(tree, "SNA_Node_Trigger", (-900, 150))
    name = helpers.add_node(tree, "SNA_Node_String", (-900, -150))
    name.value = "Cube"
    first = helpers.add_node(tree, "SNA_Node_Print", (200, 200))
    second = helpers.add_node(tree, "SNA_Node_Print", (560, 200))
    helpers.link(tree, trigger.outputs[0], first.inputs[0])
    helpers.link(tree, first.outputs[0], second.inputs[0])
    helpers.link(tree, name.outputs[0], first.inputs["text"])
    helpers.link(tree, name.outputs[0], second.inputs["text"])
    for node in tree.nodes:
        node.select = node in (trigger, name)
    helpers.flush()
    return tree, [trigger, name]


def setup():
    return build()[0]


def after(context):
    # the sidebar would cover the nodes on the right
    for area in context.window.screen.areas:
        if area.type == "NODE_EDITOR":
            area.spaces.active.show_region_ui = False
