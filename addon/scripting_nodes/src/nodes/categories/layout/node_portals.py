import bpy

from ....core import references
from ....core.references import Reference
from ... import _portals as portals
from ...base_node import ScriptingBaseNode


def _same_tree(owner, target):
    return target.id_data == owner.id_data


class SNA_Node_PortalIn(ScriptingBaseNode, bpy.types.Node):
    """Pass a connection on to Portal Out nodes elsewhere in the tree, without
    a link across it. Values can go to any number of Outs, a flow to one.
    Writes no code: the result is the same as a direct link."""

    bl_idname = "SNA_Node_PortalIn"
    bl_label = "Portal In"
    bl_width_default = portals.WIDTH
    bl_width_min = portals.WIDTH_MIN

    # the name; empty: named after what feeds it (`portals.name`)
    portal_name: bpy.props.StringProperty(name="Name", default="")

    def socket_specs(self):
        return [portals.socket_like(portals.source(self))], []

    def sync_sockets(self):
        self.repair()  # a label set from Python (scripts, the MCP server)
        return super().sync_sockets()

    def on_create(self):
        self.use_custom_color = True
        self.color = portals.pick_color(self.id_data, exclude=self)

    def copy(self, node):
        super().copy(node)
        # a copied pair is a portal of its own: tell it apart (its copied
        # Outs take the colour when synced)
        tree = self.id_data
        if getattr(tree, "nodes", None) is not None:  # not the clipboard
            self.color = portals.pick_color(tree, exclude=self)

    # -- pass-through (lib/sockets.py) -------------------------------------------

    def pass_downstream(self):
        outs = portals.outs(self)
        if portals.is_flow(self) and len(outs) > 1:
            return []  # a flow continues in one place: see the Outs' error
        return [out.outputs[0] for out in outs if out.outputs]

    # -- UI ---------------------------------------------------------------------

    def reference_label(self):
        return portals.name(self)

    def draw_label(self):
        # the arrow is drawn, never stored: the label stays the plain name
        return portals.title_in(portals.name(self))

    def draw_socket(self, context, socket, layout, text):
        """The input row carries the buttons: the title already names what
        comes in, the socket's colour says its type."""
        self._draw_buttons(layout, compact=True)
        return True

    def _draw_buttons(self, layout, compact):
        row = layout.row(align=True)
        if compact:
            row.alignment = "LEFT"  # buttons as wide as their content
        add = row.operator(
            "sna.portal_add_out", text="" if compact else "Add Out", icon="ADD"
        )
        add.node_id = self.id
        count = len(portals.outs(self))
        if count:
            text = str(count) if compact else f"Outs: {count}"
            op = row.operator("sna.portal_next_out", text=text, icon="VIEWZOOM")
            op.node_id = self.id

    def repair(self):
        portals.adopt_label(self)

    def draw_buttons_ext(self, context, layout):
        layout.prop(self, "portal_name", placeholder=portals.default_name(self))
        self._draw_buttons(layout, compact=False)
        super().draw_buttons_ext(context, layout)


class SNA_Node_PortalOut(ScriptingBaseNode, bpy.types.Node):
    """Continue what is connected to a Portal In of this tree, without a
    link from it."""

    bl_idname = "SNA_Node_PortalOut"
    bl_label = "Portal Out"
    bl_width_default = portals.WIDTH
    bl_width_min = portals.WIDTH_MIN

    portal: Reference(
        (portals.PORTAL_IN,), name="Portal", filter=_same_tree, follow_copies=True
    )

    def socket_specs(self):
        target = portals.portal_in(self)
        source = portals.source(target) if target is not None else None
        return [], [portals.socket_like(source)]

    def sync_sockets(self):
        self.repair()
        changed = super().sync_sockets()
        # the colour lives on the In: Outs take it when synced, never in draw
        target = portals.portal_in(self)
        if target is not None:
            if self.use_custom_color != target.use_custom_color:
                self.use_custom_color = target.use_custom_color
            if tuple(self.color) != tuple(target.color):
                self.color = target.color
        return changed

    # -- pass-through (lib/sockets.py) -------------------------------------------

    def pass_upstream(self):
        target = portals.portal_in(self)
        return list(target.inputs[:1]) if target is not None else []

    # -- checks -------------------------------------------------------------------

    def graph_error(self):
        target = portals.portal_in(self, same_tree=False)
        if target is None:
            return None  # see setup_hint
        if target.id_data != self.id_data:
            return "Its In is in another tree: use a function"
        if portals.is_flow(target):
            count = len(portals.outs(target))
            if count > 1:
                return f"A flow goes to one Out, not {count}"
        return None

    def setup_hint(self):
        # short: the node is narrow
        if references.is_missing(self, "portal"):
            return "Its Portal In was deleted"
        if not self.get("portal_id"):
            return "Pick a Portal In"
        return None

    # -- UI -------------------------------------------------------------------------

    def draw_label(self):
        target = portals.portal_in(self, same_tree=False)
        if target is None:
            return "Portal Out"
        return portals.title_out(portals.name(target))

    def draw(self, context, layout):
        # paired, the field would repeat the title: picked in the sidebar
        if portals.portal_in(self) is None:
            self.draw_reference(layout, "portal")

    def draw_socket(self, context, socket, layout, text):
        target = portals.portal_in(self)
        if target is None:
            return False
        row = layout.row()
        row.alignment = "RIGHT"
        op = row.operator("sna.go_to_node", text="", icon="VIEWZOOM", emboss=False)
        op.node_id = target.id
        return True

    def repair(self):
        portals.adopt_label(self)

    def draw_buttons_ext(self, context, layout):
        if portals.portal_in(self) is not None:
            self.draw_reference(layout, "portal")
        super().draw_buttons_ext(context, layout)
