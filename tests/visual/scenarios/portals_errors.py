"""Portal errors: a flow Portal In with two Outs (an error on both), an Out
whose In was deleted (red field and a hint)."""

import helpers

AREA_ONLY = True

IN, OUT = "SNA_Node_PortalIn", "SNA_Node_PortalOut"


def setup():
    tree = helpers.new_tree("Errors")
    trigger = helpers.add_node(tree, "SNA_Node_Trigger", (-600, 200))
    flow_in = helpers.add_node(tree, IN, (-350, 200))
    helpers.link(tree, trigger.outputs[0], flow_in.inputs[0])
    for i, y in enumerate((300, 20)):
        out = helpers.add_node(tree, OUT, (-50, y))
        helpers.point(out, "portal", flow_in)
        helpers.flush()
        show = helpers.add_node(tree, "SNA_Node_Print", (250, y))
        show.inputs["text"].value = f"Branch {i + 1}"
        helpers.link(tree, out.outputs[0], show.inputs[0])

    gone = helpers.add_node(tree, IN, (-350, -300))
    gone.label = "Old Value"
    orphan = helpers.add_node(tree, OUT, (-50, -300))
    helpers.point(orphan, "portal", gone)
    tree.nodes.remove(gone)
    show = helpers.add_node(tree, "SNA_Node_Print", (250, -260))
    helpers.link(tree, orphan.outputs[0], show.inputs["text"])
    for node in tree.nodes:
        node.select = False
    helpers.flush()
    return tree


def after(context):
    # the sidebar would cover the nodes on the right
    for area in context.window.screen.areas:
        if area.type == "NODE_EDITOR":
            area.spaces.active.show_region_ui = False
