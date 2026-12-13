"""Nodes wider than Blender's default maximum of 700: a long Python
Expression at width 1000 (whole line readable) above the same one at 700."""

import bpy
import helpers

AREA_ONLY = True
UI_SCALE = 1.25
CODE = (
    "bpy.context.area is not None and bpy.context.area.type == "
    "'ScriptingNodeTree' and bpy.context.space_data.edit_tree.is_editable"
)


def setup():
    tree = helpers.new_tree("Widths")
    for y, width in ((150, 1000), (-50, 700)):
        node = helpers.add_node(tree, "SNA_Node_PythonExpression", (-500, y))
        node.code = CODE
        node.width = width
        node.label = f"Python Expression (width {width})"
    return tree


def after(context):
    for area in context.window_manager.windows[0].screen.areas:
        if area.type == "NODE_EDITOR":
            area.spaces.active.show_region_ui = False
    for tree in bpy.data.node_groups:
        for node in tree.nodes:
            print("SCENARIO", node.label, "width:", node.width)
    # where the new maximum is (removed again, not in the shot)
    tree = bpy.data.node_groups["Widths"]
    probe = tree.nodes.new("SNA_Node_PythonExpression")
    probe.width = 5000
    print("SCENARIO width 5000 applied as:", probe.width)
    tree.nodes.remove(probe)
