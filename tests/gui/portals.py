"""Portals in a real node editor: Duplicate, copy and paste into another tree,
Make Group splitting a pair, Portal Link / Dissolve Portal and + Out (also
with the mouse: simulated events move the new Out, a click places it, Esc
removes it).

Runs inside GUI Blender via `python scripts/test.py --gui`. Prints
"GUI TEST PASSED" or "GUI TEST FAILED: <reason>" and quits.
"""

import os
import sys
import traceback

import bpy

sys.stdout.reconfigure(line_buffering=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helpers  # noqa: E402

IN, OUT = "SNA_Node_PortalIn", "SNA_Node_PortalOut"
state = {"step": 0}


def check(condition, reason):
    if not condition:
        raise AssertionError(reason)


def editor(tree):
    """Override for a node editor showing `tree`."""
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    area.type = "NODE_EDITOR"
    space = area.spaces.active
    space.tree_type = "ScriptingNodeTree"
    if tree is not None:
        space.node_tree = tree
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(
        window=window, area=area, region=region, space_data=space
    )


def nodes(tree, idname):
    return [n for n in tree.nodes if n.bl_idname == idname]


def select(tree, *selected):
    for node in tree.nodes:
        node.select = node in selected


def target(out):
    return out.resolve_reference("portal")


def _window_region():
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    return window, next(r for r in area.regions if r.type == "WINDOW")


def move_mouse(dx, dy):
    """Simulated mouse move to (dx, dy) from the editor's middle (needs
    --enable-event-simulate, see scripts/test.py)."""
    window, region = _window_region()
    x, y = region.x + region.width // 2 + dx, region.y + region.height // 2 + dy
    window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)


def click(dx, dy):
    window, region = _window_region()
    x, y = region.x + region.width // 2 + dx, region.y + region.height // 2 + dy
    for value in ("PRESS", "RELEASE"):
        window.event_simulate(type="LEFTMOUSE", value=value, x=x, y=y)


def press(key):
    window, _region = _window_region()
    for value in ("PRESS", "RELEASE"):
        window.event_simulate(type=key, value=value)


def moving():
    window = bpy.context.window_manager.windows[0]
    return any("translate" in op.bl_idname.lower() for op in window.modal_operators)


def build(tree):
    """Trigger -> Print, its text from a String through a portal."""
    trigger = helpers.add_node(tree, "SNA_Node_Trigger", (-400, 0))
    show = helpers.add_node(tree, "SNA_Node_Print", (300, 0))
    text = helpers.add_node(tree, "SNA_Node_String", (-400, -250))
    text.value = "through"
    helpers.link(tree, trigger.outputs[0], show.inputs[0])
    portal_in = helpers.add_node(tree, IN, (-150, -250))
    out = helpers.add_node(tree, OUT, (100, -150))
    helpers.link(tree, text.outputs[0], portal_in.inputs[0])
    helpers.point(out, "portal", portal_in)
    helpers.flush()
    helpers.link(tree, out.outputs[0], show.inputs["text"])
    helpers.flush()
    return trigger, show, text, portal_in, out


def step():
    try:
        s = state["step"]
        state["step"] += 1
        if s == 0:
            helpers.enable_addon()
            bpy.context.scene.sna.addon.addon_name = "Portal Test"
            tree = helpers.new_tree("Main")
            _, _, _, portal_in, out = build(tree)
            state.update(portal_in=portal_in.name, out=out.name)
            # Ctrl+D of the pair: the copies are a pair of their own
            select(tree, portal_in, out)
            with editor(tree):
                check(bpy.ops.node.duplicate() == {"FINISHED"}, "duplicate failed")
        elif s == 1:
            helpers.flush()
            tree = bpy.data.node_groups["Main"]
            portal_in, out = tree.nodes[state["portal_in"]], tree.nodes[state["out"]]
            ins, outs = nodes(tree, IN), nodes(tree, OUT)
            check(len(ins) == 2 and len(outs) == 2, "pair not duplicated")
            new_in = next(n for n in ins if n != portal_in)
            new_out = next(n for n in outs if n != out)
            check(target(out) == portal_in, "original Out lost its In")
            check(target(new_out) == new_in, "copied Out points at the original")
            check(tuple(new_out.color) == tuple(new_in.color), "colour not taken")
            check(tuple(new_in.color) != tuple(portal_in.color), "same colour")
            tree.nodes.remove(new_in)
            tree.nodes.remove(new_out)
            # an Out duplicated alone reads the original In
            select(tree, out)
            with editor(tree):
                bpy.ops.node.duplicate()
        elif s == 2:
            helpers.flush()
            tree = bpy.data.node_groups["Main"]
            portal_in, out = tree.nodes[state["portal_in"]], tree.nodes[state["out"]]
            outs = nodes(tree, OUT)
            check(len(outs) == 2, "Out not duplicated")
            check(all(target(o) == portal_in for o in outs), "Out alone repointed")
            tree.nodes.remove(next(o for o in outs if o != out))
            # copy the pair, paste it into another tree
            select(tree, portal_in, out)
            other = helpers.new_tree("Other")
            with editor(tree):
                bpy.ops.node.clipboard_copy()
            with editor(other):
                check(bpy.ops.node.clipboard_paste() == {"FINISHED"}, "paste failed")
        elif s == 3:
            helpers.sn("src.core.scheduler").request_full()
            helpers.flush()
            other = bpy.data.node_groups["Other"]
            pasted_in, pasted_out = nodes(other, IN)[0], nodes(other, OUT)[0]
            check(target(pasted_out) == pasted_in, "pasted Out not paired")
            errors = helpers.sn("src.core.errors").node_errors
            check(pasted_out.id not in errors, errors.get(pasted_out.id, ""))
            bpy.data.node_groups.remove(other)

            # Make Group with the Out inside, the In outside: a parameter
            tree = bpy.data.node_groups["Main"]
            show = nodes(tree, "SNA_Node_Print")[0]
            out = tree.nodes[state["out"]]
            state["direct"] = "'through'" in helpers.tree_source(tree)
            select(tree, show, out)
            with editor(tree):
                check(bpy.ops.sna.make_group() == {"FINISHED"}, "make group failed")
        elif s == 4:
            helpers.flush()
            tree = bpy.data.node_groups["Main"]
            group = next(
                t for t in bpy.data.node_groups if t != tree and t.name != "Other"
            )
            check(not nodes(group, OUT) and not nodes(tree, OUT), "Out left over")
            check(not nodes(tree, IN), "In without Outs left over")
            call = nodes(tree, "SNA_Node_Group")[0]
            text = nodes(tree, "SNA_Node_String")[0]
            check(
                any(l.from_node == text and l.to_node == call for l in tree.links),
                "the portal didn't become a parameter",
            )
            check(helpers.sn("src.core.errors").addon_error is None, "addon error")
            check("'through'" in helpers.tree_source(tree), "value lost")

            # Portal Link, then Dissolve Portal, with the operators
            fresh = helpers.new_tree("Linked")
            trigger, show, text, portal_in, out = build(fresh)
            portals = helpers.sn("src.nodes._portals")
            portals.dissolve_nodes(fresh, [portal_in])
            helpers.flush()
            direct = helpers.tree_source(fresh)
            select(fresh, text)
            with editor(fresh):
                check(bpy.ops.sna.portal_link() == {"FINISHED"}, "portal link")
            helpers.flush()
            ins = nodes(fresh, IN)
            check(len(ins) == 1 and len(nodes(fresh, OUT)) == 1, "no portal made")
            check(helpers.tree_source(fresh) == direct, "portal changed the code")
            # + Out (without a mouse: next to the In) and jumping to the Outs
            with editor(fresh):
                result = bpy.ops.sna.portal_add_out(node_id=ins[0].id)
                check(result == {"FINISHED"}, "add out")
                check(len(portals.outs(ins[0])) == 2, "Out not added")
                bpy.ops.sna.portal_next_out(node_id=ins[0].id)
                check(fresh.nodes.active in portals.outs(ins[0]), "didn't jump")
                select(fresh, ins[0])
                check(bpy.ops.sna.portal_dissolve() == {"FINISHED"}, "dissolve")
            helpers.flush()
            check(not nodes(fresh, IN) and not nodes(fresh, OUT), "not dissolved")
            check(helpers.tree_source(fresh) == direct, "dissolve changed the code")

            # + Out with the mouse: the Out hangs on the mouse until a click
            mouse = helpers.new_tree("Mouse")
            text = helpers.add_node(mouse, "SNA_Node_String", (-300, 0))
            portal_in = helpers.add_node(mouse, IN, (-100, 0))
            helpers.link(mouse, text.outputs[0], portal_in.inputs[0])
            helpers.flush()
            state["mouse_in"] = portal_in.id
            with editor(mouse):
                pass
            move_mouse(0, 0)
        elif s == 5:
            tree = bpy.data.node_groups["Mouse"]
            with editor(tree):
                result = bpy.ops.sna.portal_add_out(
                    "INVOKE_DEFAULT", node_id=state["mouse_in"]
                )
            check(result == {"FINISHED"}, f"add out: {result}")
            check(moving(), "the Out isn't attached to the mouse")
            outs = nodes(tree, OUT)
            check(len(outs) == 1 and target(outs[0]) is not None, "Out not paired")
            state["start"] = outs[0].location.copy()
            for i in range(1, 6):
                move_mouse(30 * i, -20 * i)
        elif s == 6:
            tree = bpy.data.node_groups["Mouse"]
            out = nodes(tree, OUT)[0]
            check(out.location != state["start"], "the Out didn't follow the mouse")
            click(150, -100)
        elif s == 7:
            helpers.flush()
            tree = bpy.data.node_groups["Mouse"]
            check(not moving(), "still moving after the click")
            (out,) = nodes(tree, OUT)
            check(target(out) == nodes(tree, IN)[0], "placed Out lost its In")
            check(out.outputs[0].bl_idname == "ScriptingStringSocket", "not typed")
            check(out.draw_label().startswith("String"), out.draw_label())
            # Esc removes it again, like a node added from the menu
            with editor(tree):
                bpy.ops.sna.portal_add_out("INVOKE_DEFAULT", node_id=state["mouse_in"])
            check(len(nodes(tree, OUT)) == 2 and moving(), "second Out")
            press("ESC")
        elif s == 8:
            tree = bpy.data.node_groups["Mouse"]
            check(not moving(), "still moving after Esc")
            check(len(nodes(tree, OUT)) == 1, "Esc didn't remove the Out")
            print("GUI TEST PASSED")
            bpy.ops.wm.quit_blender()
            return None
    except Exception:
        traceback.print_exc()
        print("GUI TEST FAILED: " + traceback.format_exc().strip().splitlines()[-1])
        bpy.ops.wm.quit_blender()
        return None
    return 0.3


bpy.app.timers.register(step, first_interval=1.0)
