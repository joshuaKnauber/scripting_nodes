"""Portals (Portal In / Portal Out): the compiler follows them like links, so
a graph with portals compiles to the code of the directly wired graph."""

import unittest

import bpy
import helpers

IN, OUT = "SNA_Node_PortalIn", "SNA_Node_PortalOut"


def errors():
    return helpers.sn("src.core.errors").node_errors


def portals():
    return helpers.sn("src.nodes._portals")


def set_portal(out, portal_in):
    """Point an Out at an In without syncing (like a saved or copied file)."""
    out["portal_id"] = portal_in.id


def connect(tree, from_socket, to_socket, portal):
    """`from_socket` -> `to_socket`, directly or through a new portal pair."""
    if not portal:
        helpers.link(tree, from_socket, to_socket)
        return None, None
    portal_in = helpers.add_node(tree, IN)
    out = helpers.add_node(tree, OUT)
    helpers.link(tree, from_socket, portal_in.inputs[0])
    set_portal(out, portal_in)
    helpers.link(tree, out.outputs[0], to_socket)
    return portal_in, out


class PortalTest(unittest.TestCase):
    def setUp(self):
        helpers.reset_file()

    def source(self, build, portal):
        """Source of the tree `build(tree, portal)` builds, in a new file."""
        helpers.reset_file()
        bpy.context.scene.sna.addon.addon_name = "Portal Test"
        tree = helpers.new_tree("Main")
        build(tree, portal)
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        return helpers.tree_source(tree)

    def assertSameAsLink(self, build):
        direct = self.source(build, False)
        through = self.source(build, True)
        self.assertEqual(direct, through)
        return through

    # -- compiles like a link -----------------------------------------------------

    def test_value(self):
        def build(tree, portal):
            trigger = helpers.add_node(tree, "SNA_Node_Trigger")
            show = helpers.add_node(tree, "SNA_Node_Print")
            text = helpers.add_node(tree, "SNA_Node_String")
            text.value = "through"
            helpers.link(tree, trigger.outputs[0], show.inputs[0])
            connect(tree, text.outputs[0], show.inputs["text"], portal)

        self.assertIn("'through'", self.assertSameAsLink(build))

    def test_program_flow(self):
        def build(tree, portal):
            trigger = helpers.add_node(tree, "SNA_Node_Trigger")
            first = helpers.add_node(tree, "SNA_Node_Print")
            second = helpers.add_node(tree, "SNA_Node_Print")
            first.inputs["text"].value = "one"
            second.inputs["text"].value = "two"
            connect(tree, trigger.outputs[0], first.inputs[0], portal)
            connect(tree, first.outputs[0], second.inputs[0], portal)

        source = self.assertSameAsLink(build)
        self.assertIn("'one'", source)
        self.assertIn("'two'", source)

    def test_interface_flow(self):
        def build(tree, portal):
            panel = helpers.add_node(tree, "SNA_Node_Panel")
            label = helpers.add_node(tree, "SNA_Node_Label")
            label.inputs["text"].value = "Hello"
            connect(tree, panel.outputs["body"], label.inputs[0], portal)

        self.assertIn("'Hello'", self.assertSameAsLink(build))

    def test_types_and_kinds_reach_the_out(self):
        tree = helpers.new_tree()
        panel = helpers.add_node(tree, "SNA_Node_Panel")
        number = helpers.add_node(tree, "SNA_Node_Float")
        flow_in = helpers.add_node(tree, IN)
        helpers.link(tree, panel.outputs["body"], flow_in.inputs[0])
        flow_out = helpers.add_node(tree, OUT)
        helpers.point(flow_out, "portal", flow_in)
        value_in = helpers.add_node(tree, IN)
        helpers.link(tree, number.outputs[0], value_in.inputs[0])
        value_out = helpers.add_node(tree, OUT)
        helpers.point(value_out, "portal", value_in)
        helpers.flush()
        self.assertEqual(flow_out.outputs[0].bl_idname, "ScriptingFlowSocket")
        self.assertEqual(flow_out.outputs[0].kind, "INTERFACE")
        self.assertEqual(flow_in.inputs[0].kind, "INTERFACE")
        self.assertEqual(value_out.outputs[0].bl_idname, "ScriptingFloatSocket")

    def test_several_outs_of_a_value(self):
        def build(tree, portal):
            trigger = helpers.add_node(tree, "SNA_Node_Trigger")
            first = helpers.add_node(tree, "SNA_Node_Print")
            second = helpers.add_node(tree, "SNA_Node_Print")
            text = helpers.add_node(tree, "SNA_Node_String")
            text.value = "shared"
            helpers.link(tree, trigger.outputs[0], first.inputs[0])
            helpers.link(tree, first.outputs[0], second.inputs[0])
            portal_in, _ = connect(tree, text.outputs[0], first.inputs["text"], portal)
            if portal:
                out = helpers.add_node(tree, OUT)
                set_portal(out, portal_in)
                helpers.link(tree, out.outputs[0], second.inputs["text"])
            else:
                helpers.link(tree, text.outputs[0], second.inputs["text"])

        self.assertEqual(self.assertSameAsLink(build).count("'shared'"), 2)

    def test_loop_item(self):
        """Inside the loop it works, after it the reader shows the error a
        direct link gives."""
        found = {}

        def build(tree, portal):
            trigger = helpers.add_node(tree, "SNA_Node_Trigger")
            repeat = helpers.add_node(tree, "SNA_Node_Repeat")
            inside = helpers.add_node(tree, "SNA_Node_Print")
            after = helpers.add_node(tree, "SNA_Node_Print")
            helpers.link(tree, trigger.outputs[0], repeat.inputs[0])
            helpers.link(tree, repeat.outputs["loop"], inside.inputs[0])
            helpers.link(tree, repeat.outputs["next"], after.inputs[0])
            portal_in, _ = connect(
                tree, repeat.outputs["index"], inside.inputs["text"], portal
            )
            if portal:
                out = helpers.add_node(tree, OUT)
                set_portal(out, portal_in)
                helpers.link(tree, out.outputs[0], after.inputs["text"])
            else:
                helpers.link(tree, repeat.outputs["index"], after.inputs["text"])
            found[portal] = after

        direct = self.source(build, False)
        direct_error = errors().get(found[False].id)
        through = self.source(build, True)
        self.assertEqual(direct, through)
        self.assertIn("for index in range(3):", through)
        self.assertIsNotNone(direct_error)
        self.assertEqual(errors().get(found[True].id), direct_error)

    # -- unfinished setups ------------------------------------------------------------

    def test_unconnected_in_gives_the_default(self):
        def build(tree, portal):
            trigger = helpers.add_node(tree, "SNA_Node_Trigger")
            show = helpers.add_node(tree, "SNA_Node_Print")
            show.inputs["text"].value = "default"
            helpers.link(tree, trigger.outputs[0], show.inputs[0])
            if portal:
                portal_in = helpers.add_node(tree, IN)
                out = helpers.add_node(tree, OUT)
                set_portal(out, portal_in)
                helpers.link(tree, out.outputs[0], show.inputs["text"])

        self.assertIn("'default'", self.assertSameAsLink(build))

    def test_unconnected_flow_isnt_compiled(self):
        tree = helpers.new_tree()
        portal_in = helpers.add_node(tree, IN)
        out = helpers.add_node(tree, OUT)
        show = helpers.add_node(tree, "SNA_Node_Print")
        show.inputs["text"].value = "never"
        helpers.point(out, "portal", portal_in)
        helpers.link(tree, out.outputs[0], show.inputs[0])
        helpers.flush()
        self.assertNotIn("never", helpers.tree_source(tree))
        self.assertIsNone(helpers.sn("src.core.errors").addon_error)

    def test_deleted_in(self):
        tree = helpers.new_tree()
        trigger = helpers.add_node(tree, "SNA_Node_Trigger")
        show = helpers.add_node(tree, "SNA_Node_Print")
        show.inputs["text"].value = "fallback"
        text = helpers.add_node(tree, "SNA_Node_String")
        text.value = "portal"
        helpers.link(tree, trigger.outputs[0], show.inputs[0])
        portal_in, out = connect(tree, text.outputs[0], show.inputs["text"], True)
        helpers.flush()
        self.assertIn("'portal'", helpers.tree_source(tree))
        tree.nodes.remove(portal_in)
        tree.update()
        helpers.flush()
        source = helpers.tree_source(tree)
        self.assertIn("'fallback'", source)
        self.assertTrue(helpers.sn("src.core.references").is_missing(out, "portal"))
        self.assertIn("deleted", out.setup_hint())
        self.assertNotIn(out.id, errors())
        self.assertEqual(out.draw_label(), "Portal Out")

    def test_out_without_in_asks_for_one(self):
        tree = helpers.new_tree()
        out = helpers.add_node(tree, OUT)
        helpers.flush()
        self.assertIn("Pick", out.setup_hint())

    def test_two_outs_of_a_flow_is_an_error_on_both(self):
        tree = helpers.new_tree()
        trigger = helpers.add_node(tree, "SNA_Node_Trigger")
        first = helpers.add_node(tree, "SNA_Node_Print")
        second = helpers.add_node(tree, "SNA_Node_Print")
        first.inputs["text"].value = "first"
        second.inputs["text"].value = "second"
        portal_in, out = connect(tree, trigger.outputs[0], first.inputs[0], True)
        other = helpers.add_node(tree, OUT)
        set_portal(other, portal_in)
        helpers.flush()
        helpers.link(tree, other.outputs[0], second.inputs[0])
        helpers.flush()
        for node in (out, other):
            self.assertIn("A flow goes to one Out, not 2", errors().get(node.id, ""))
        self.assertNotIn(portal_in.id, errors())
        source = helpers.tree_source(tree)
        self.assertNotIn("'first'", source)
        self.assertNotIn("'second'", source)
        tree.nodes.remove(other)
        tree.update()
        helpers.flush()
        self.assertNotIn(out.id, errors())
        self.assertIn("'first'", helpers.tree_source(tree))

    def test_out_in_another_tree(self):
        tree = helpers.new_tree("A")
        other = helpers.new_tree("B")
        text = helpers.add_node(tree, "SNA_Node_String")
        portal_in = helpers.add_node(tree, IN)
        helpers.link(tree, text.outputs[0], portal_in.inputs[0])
        out = helpers.add_node(other, OUT)
        set_portal(out, portal_in)
        trigger = helpers.add_node(other, "SNA_Node_Trigger")
        show = helpers.add_node(other, "SNA_Node_Print")
        helpers.link(other, trigger.outputs[0], show.inputs[0])
        helpers.link(other, out.outputs[0], show.inputs["text"])
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        self.assertEqual(
            errors().get(out.id),
            "Its In is in another tree: use a function",
        )
        # the field only offers Ins of its own tree
        field = helpers.sn("src.core.references").fields(out)["portal"]
        self.assertEqual(field.candidates(out), [])
        self.assertIsNone(helpers.sn("src.core.errors").addon_error)

    # -- names and colours --------------------------------------------------------------

    def test_name_and_colour_live_on_the_in(self):
        tree = helpers.new_tree()
        number = helpers.add_node(tree, "SNA_Node_Float")
        portal_in = helpers.add_node(tree, IN)
        arrow = portals().ARROW
        self.assertEqual(portal_in.draw_label(), f"{arrow} Portal")
        helpers.link(tree, number.outputs[0], portal_in.inputs[0])
        out = helpers.add_node(tree, OUT)
        helpers.point(out, "portal", portal_in)
        helpers.flush()
        # the arrow leads in on the In, out on the Out
        self.assertEqual(portal_in.draw_label(), f"{arrow} Float")
        self.assertEqual(out.draw_label(), f"Float {arrow}")
        portal_in.label = "Speed"
        self.assertEqual(out.draw_label(), f"Speed {arrow}")
        self.assertTrue(portal_in.use_custom_color)
        self.assertTrue(out.use_custom_color)
        self.assertEqual(tuple(out.color), tuple(portal_in.color))
        second = helpers.add_node(tree, IN)
        self.assertNotEqual(tuple(second.color), tuple(portal_in.color))

    def test_flow_name_comes_from_its_node(self):
        tree = helpers.new_tree()
        trigger = helpers.add_node(tree, "SNA_Node_Trigger")
        panel = helpers.add_node(tree, "SNA_Node_Panel")
        main = helpers.add_node(tree, IN)
        body = helpers.add_node(tree, IN)
        helpers.link(tree, trigger.outputs[0], main.inputs[0])
        helpers.link(tree, panel.outputs["body"], body.inputs[0])
        helpers.flush()
        self.assertEqual(portals().name(main), "Trigger")
        self.assertTrue(body.draw_label().endswith("› Draw"), body.draw_label())

    def test_a_label_renames_the_portal_and_isnt_stored(self):
        """Blender draws a set label instead of draw_label(): a label typed
        on either end moves into the In's name, the titles keep their arrow."""
        tree = helpers.new_tree()
        number = helpers.add_node(tree, "SNA_Node_Float")
        portal_in = helpers.add_node(tree, IN)
        helpers.link(tree, number.outputs[0], portal_in.inputs[0])
        out = helpers.add_node(tree, OUT)
        helpers.point(out, "portal", portal_in)
        portal_in.label = "Speed"
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        arrow = portals().ARROW
        self.assertEqual((portal_in.label, portal_in.portal_name), ("", "Speed"))
        self.assertEqual(portal_in.draw_label(), f"{arrow} Speed")
        self.assertEqual(out.draw_label(), f"Speed {arrow}")
        # the label of an Out renames the portal too
        out.label = "Velocity"
        portal_in.repair()
        out.repair()
        self.assertEqual((out.label, portal_in.portal_name), ("", "Velocity"))
        self.assertEqual(portal_in.reference_label(), "Velocity")
        # an Out without an In keeps its label
        lonely = helpers.add_node(tree, OUT)
        lonely.label = "Mine"
        lonely.repair()
        self.assertEqual(lonely.label, "Mine")

    # -- copies -------------------------------------------------------------------------

    def copy(self, node, tree=None):
        """A copy of `node` the way Blender's Duplicate / Paste makes one:
        same settings, `copy()` marks where it came from."""
        tree = tree or node.id_data
        new = helpers.add_node(tree, node.bl_idname)
        new["sn_copied_from"] = node.id
        if node.get("portal_id"):
            new["portal_id"] = node["portal_id"]
        return new

    def test_duplicated_pair_stays_paired(self):
        tree = helpers.new_tree()
        portal_in = helpers.add_node(tree, IN)
        out = helpers.add_node(tree, OUT)
        helpers.point(out, "portal", portal_in)
        helpers.flush()
        new_in, new_out = self.copy(portal_in), self.copy(out)
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        self.assertEqual(new_out.resolve_reference("portal"), new_in)
        self.assertEqual(out.resolve_reference("portal"), portal_in)

    def test_out_duplicated_alone_reads_the_original(self):
        tree = helpers.new_tree()
        portal_in = helpers.add_node(tree, IN)
        out = helpers.add_node(tree, OUT)
        helpers.point(out, "portal", portal_in)
        helpers.flush()
        new_out = self.copy(out)
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        self.assertEqual(new_out.resolve_reference("portal"), portal_in)

    def test_pair_pasted_into_another_tree_stays_paired(self):
        tree = helpers.new_tree("A")
        other = helpers.new_tree("B")
        portal_in = helpers.add_node(tree, IN)
        out = helpers.add_node(tree, OUT)
        helpers.point(out, "portal", portal_in)
        helpers.flush()
        new_in, new_out = self.copy(portal_in, other), self.copy(out, other)
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        self.assertEqual(new_out.resolve_reference("portal"), new_in)
        self.assertNotIn(new_out.id, errors())

    def test_duplicated_tree_keeps_its_pairs(self):
        tree = helpers.new_tree("A")
        text = helpers.add_node(tree, "SNA_Node_String")
        portal_in = helpers.add_node(tree, IN)
        helpers.link(tree, text.outputs[0], portal_in.inputs[0])
        out = helpers.add_node(tree, OUT)
        helpers.point(out, "portal", portal_in)
        helpers.flush()
        copy = tree.copy()
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        copy_in = next(n for n in copy.nodes if n.bl_idname == IN)
        copy_out = next(n for n in copy.nodes if n.bl_idname == OUT)
        self.assertEqual(copy_out.resolve_reference("portal"), copy_in)
        self.assertEqual(out.resolve_reference("portal"), portal_in)

    # -- cycles -------------------------------------------------------------------------

    def test_cycle_through_a_portal_is_removed_like_a_link_cycle(self):
        tree = helpers.new_tree()
        math = helpers.add_node(tree, "SNA_Node_Math")
        portal_in, out = connect(tree, math.outputs[0], math.inputs[0], True)
        helpers.flush()  # must not recurse
        helpers.tree_source(tree)
        self.assertFalse(math.inputs[0].is_linked and portal_in.inputs[0].is_linked)
        # the same with a direct link
        helpers.link(tree, math.outputs[0], math.inputs[1])
        self.assertFalse(math.inputs[1].is_linked)

    def test_flow_cycle_through_a_portal(self):
        tree = helpers.new_tree()
        trigger = helpers.add_node(tree, "SNA_Node_Trigger")
        show = helpers.add_node(tree, "SNA_Node_Print")
        helpers.link(tree, trigger.outputs[0], show.inputs[0])
        portal_in = helpers.add_node(tree, IN)
        helpers.link(tree, show.outputs[0], portal_in.inputs[0])
        out = helpers.add_node(tree, OUT)
        set_portal(out, portal_in)
        helpers.flush()
        helpers.link(tree, out.outputs[0], show.inputs[0])  # replaces Trigger's
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        helpers.tree_source(tree)
        self.assertFalse(show.outputs[0].is_linked and show.inputs[0].is_linked)

    def test_portals_linked_into_each_other(self):
        """An Out feeding its own In is a cycle, not an endless walk."""
        tree = helpers.new_tree()
        portal_in = helpers.add_node(tree, IN)
        out = helpers.add_node(tree, OUT)
        set_portal(out, portal_in)
        tree.links.new(out.outputs[0], portal_in.inputs[0])
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        self.assertEqual(portals().name(portal_in), "Portal")
        self.assertFalse(portal_in.inputs[0].is_linked)

    # -- chains -------------------------------------------------------------------------

    def test_chain_gets_its_types_in_one_flush(self):
        tree = helpers.new_tree()
        number = helpers.add_node(tree, "SNA_Node_Float")
        first_in = helpers.add_node(tree, IN)
        first_out = helpers.add_node(tree, OUT)
        second_in = helpers.add_node(tree, IN)
        second_out = helpers.add_node(tree, OUT)
        trigger = helpers.add_node(tree, "SNA_Node_Trigger")
        show = helpers.add_node(tree, "SNA_Node_Print")
        helpers.flush()
        set_portal(first_out, first_in)
        set_portal(second_out, second_in)
        tree.links.new(number.outputs[0], first_in.inputs[0])
        tree.links.new(first_out.outputs[0], second_in.inputs[0])
        tree.links.new(second_out.outputs[0], show.inputs["text"])
        tree.links.new(trigger.outputs[0], show.inputs[0])
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        for node in (first_in, second_in):
            self.assertEqual(node.inputs[0].bl_idname, "ScriptingFloatSocket")
        for node in (first_out, second_out):
            self.assertEqual(node.outputs[0].bl_idname, "ScriptingFloatSocket")
        self.assertIn("log(str(1.0))", helpers.tree_source(tree))

    # -- editing ------------------------------------------------------------------------

    def test_portal_link_and_dissolve_round_trip(self):
        def build(tree, portal):
            trigger = helpers.add_node(tree, "SNA_Node_Trigger")
            first = helpers.add_node(tree, "SNA_Node_Print", (300, 0))
            second = helpers.add_node(tree, "SNA_Node_Print", (600, 0))
            text = helpers.add_node(tree, "SNA_Node_String", (0, -300))
            text.value = "linked"
            helpers.link(tree, trigger.outputs[0], first.inputs[0])
            helpers.link(tree, first.outputs[0], second.inputs[0])
            helpers.link(tree, text.outputs[0], first.inputs["text"])
            helpers.link(tree, text.outputs[0], second.inputs["text"])

        direct = self.source(build, False)
        tree = bpy.data.node_groups["Main"]
        trigger = next(n for n in tree.nodes if n.bl_idname == "SNA_Node_Trigger")
        text = next(n for n in tree.nodes if n.bl_idname == "SNA_Node_String")
        made = portals().portal_link(tree, [trigger, text])
        tree.update()
        helpers.flush()
        self.assertEqual(len(made), 2)  # the flow and the text
        self.assertEqual(sorted(len(outs) for _, outs in made), [1, 2])
        self.assertFalse(
            any(
                link.from_node == text
                for link in tree.links
                if link.to_node.bl_idname == "SNA_Node_Print"
            )
        )
        self.assertEqual(helpers.tree_source(tree), direct)
        ins = [n for n in tree.nodes if n.bl_idname == IN]
        portals().dissolve_nodes(tree, ins)
        tree.update()
        helpers.flush()
        self.assertEqual([n for n in tree.nodes if n.bl_idname in (IN, OUT)], [])
        self.assertEqual(helpers.tree_source(tree), direct)

    def test_portal_link_places_portals_on_free_spots(self):
        """In a crowded graph the new portals overlap no node, Ins sit right
        of their source, Outs left of their reader, aligned with the socket
        where there is room."""
        tree = helpers.new_tree()
        trigger = helpers.add_node(tree, "SNA_Node_Trigger", (0, 0))
        text = helpers.add_node(tree, "SNA_Node_String", (0, -130))
        number = helpers.add_node(tree, "SNA_Node_Float", (0, -240))
        # a node right where the In of the text would go
        helpers.add_node(tree, "SNA_Node_String", (180, -130))
        first = helpers.add_node(tree, "SNA_Node_Print", (600, 0))
        second = helpers.add_node(tree, "SNA_Node_Print", (800, 0))
        third = helpers.add_node(tree, "SNA_Node_Print", (800, -160))
        helpers.link(tree, trigger.outputs[0], first.inputs[0])
        helpers.link(tree, first.outputs[0], second.inputs[0])
        helpers.link(tree, text.outputs[0], first.inputs["text"])
        helpers.link(tree, text.outputs[0], second.inputs["text"])
        helpers.link(tree, number.outputs[0], third.inputs["text"])
        made = portals().portal_link(tree, [trigger, text, number])
        self.assertEqual(len(made), 3)

        p = portals()
        new = [node for pair in made for node in (pair[0], *pair[1])]
        for node in new:
            left, top, right, bottom = p._box(node)
            for other in tree.nodes:
                if other == node:
                    continue
                o_left, o_top, o_right, o_bottom = p._box(other)
                overlap = (
                    left < o_right and right > o_left and top > o_bottom
                ) and bottom < o_top
                self.assertFalse(overlap, f"{node.name} overlaps {other.name}")
        for portal_in, outs in made:
            source = portal_in.inputs[0].links[0].from_node
            self.assertGreater(p._box(portal_in)[0], p._box(source)[2])
            for out in outs:
                reader = out.outputs[0].links[0].to_node
                self.assertLess(p._box(out)[2], p._box(reader)[0])
        # with room, the trigger's In and its Out are level with the sockets
        trigger_in, (trigger_out,) = made[0]
        self.assertAlmostEqual(
            trigger_in.location_absolute.y - (p.IN_HEIGHT - p.LAST_INPUT),
            p._output_y(trigger, trigger.outputs[0]),
        )
        self.assertAlmostEqual(
            trigger_out.location_absolute.y - p.FIRST_OUTPUT,
            p._input_y(first, first.inputs[0]),
        )

    def test_portal_link_between_selected_nodes(self):
        tree = helpers.new_tree()
        trigger = helpers.add_node(tree, "SNA_Node_Trigger")
        first = helpers.add_node(tree, "SNA_Node_Print")
        second = helpers.add_node(tree, "SNA_Node_Print")
        helpers.link(tree, trigger.outputs[0], first.inputs[0])
        helpers.link(tree, first.outputs[0], second.inputs[0])
        made = portals().portal_link(tree, [first, second])
        self.assertEqual(len(made), 1)
        self.assertTrue(trigger.outputs[0].links[0].to_node == first)

    def test_dissolving_one_out_keeps_the_others(self):
        tree = helpers.new_tree()
        text = helpers.add_node(tree, "SNA_Node_String")
        first = helpers.add_node(tree, "SNA_Node_Print")
        second = helpers.add_node(tree, "SNA_Node_Print")
        portal_in, out = connect(tree, text.outputs[0], first.inputs["text"], True)
        other = helpers.add_node(tree, OUT)
        set_portal(other, portal_in)
        helpers.flush()
        helpers.link(tree, other.outputs[0], second.inputs["text"])
        portals().dissolve_nodes(tree, [out])
        self.assertEqual(first.inputs["text"].links[0].from_node, text)
        self.assertEqual(portals().outs(portal_in), [other])
        portals().dissolve_nodes(tree, [other])
        self.assertEqual([n for n in tree.nodes if n.bl_idname in (IN, OUT)], [])

    def test_make_group_split(self):
        """The pairs a selection splits are dissolved (they become interface
        sockets), pairs inside it stay."""
        tree = helpers.new_tree()
        text = helpers.add_node(tree, "SNA_Node_String")
        show = helpers.add_node(tree, "SNA_Node_Print")
        portal_in, out = connect(tree, text.outputs[0], show.inputs["text"], True)
        helpers.flush()
        pairs = portals().split_by([show, out])  # Out inside, In outside
        self.assertEqual(pairs, [(out, portal_in)])
        self.assertEqual(portals().split_by([show]), [])  # both outside
        self.assertEqual(portals().split_by([show, out, portal_in, text]), [])
        pairs = portals().split_by([portal_in, text])  # In inside
        self.assertEqual(pairs, [(out, portal_in)])


if __name__ == "__main__":
    unittest.main()
