"""The icon picker's search filters while typing: simulated key presses go
into the popup's search field (it's active as soon as the popup opens) and
the grid is drawn again with what was typed.

Runs inside GUI Blender via `python scripts/test.py --gui` (with
--enable-event-simulate). Prints "GUI TEST PASSED" or "GUI TEST FAILED:
<reason>" and quits.
"""

import os
import sys
import traceback

import bpy

sys.stdout.reconfigure(line_buffering=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helpers  # noqa: E402

state = {"step": 0, "searches": []}


def check(condition, reason):
    if not condition:
        raise AssertionError(reason)


def editor():
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    return window, area, next(r for r in area.regions if r.type == "WINDOW")


def step():
    try:
        s = state["step"]
        state["step"] += 1
        window, area, region = editor()
        if s == 0:
            helpers.enable_addon()
            ui = helpers.sn("src.sockets.ui.icon_picker")
            draw = ui.draw

            def recording_draw(op, layout):
                state["searches"].append(op.search)
                return draw(op, layout)

            ui.draw = recording_draw  # the operator draws through the module
            tree = helpers.new_tree("Icons")
            helpers.add_node(tree, "SNA_Node_Label")
            area.type = "NODE_EDITOR"
            space = area.spaces.active
            space.tree_type = "ScriptingNodeTree"
            space.node_tree = tree
        elif s == 2:
            x, y = region.x + 300, region.y + region.height - 200
            window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
        elif s == 3:
            socket = bpy.data.node_groups["Icons"].nodes["Label"].inputs["icon"]
            with bpy.context.temp_override(
                window=window, area=area, region=region, sna_icon_owner=socket
            ):
                result = bpy.ops.sna.pick_icon("INVOKE_DEFAULT", prop_name="value")
            check(result == {"RUNNING_MODAL"}, f"popup didn't open: {result}")
        elif s == 5:
            check(state["searches"] == [""], f"drawn: {state['searches']}")
            for char in "monkey":
                window.event_simulate(type=char.upper(), value="PRESS", unicode=char)
                window.event_simulate(type=char.upper(), value="RELEASE")
        elif s == 7:
            check(state["searches"][-1] == "monkey", f"drawn: {state['searches']}")
            found = helpers.sn("src.lib.icons").search_icons("monkey")
            check("MONKEY" in found, f"found: {found}")
            print("GUI TEST PASSED")
            bpy.ops.wm.quit_blender()
            return None
    except Exception:
        traceback.print_exc()
        print("GUI TEST FAILED: " + traceback.format_exc().strip().splitlines()[-1])
        bpy.ops.wm.quit_blender()
        return None
    return 0.4


bpy.app.timers.register(step, first_interval=1.0)
