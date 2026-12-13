"""Portal operators: add an Out to an In, jump to an In's Outs, replace links
by portals (Portal Link) and portals by links (Dissolve Portal)."""

import bpy

from .....core import references, scheduler
from .....lib.trees import node_by_id
from .....node_tree.ops.go_to_node import go_to_node
from .... import _portals as portals


def _sn_editor(context):
    space = context.space_data
    return (
        space is not None
        and space.type == "NODE_EDITOR"
        and space.tree_type == "ScriptingNodeTree"
        and space.edit_tree is not None
    )


def _is_portal(node):
    return portals.is_in(node) or portals.is_out(node)


class SNA_OT_PortalAddOut(bpy.types.Operator):
    """Add a Portal Out continuing this Portal In"""

    bl_idname = "sna.portal_add_out"
    bl_label = "Add Portal Out"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    node_id: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        portal_in = node_by_id(self.node_id)
        if portal_in is None:
            return {"CANCELLED"}
        if not _sn_editor(context) or context.space_data.edit_tree != portal_in.id_data:
            return self.execute(context)
        for node in portal_in.id_data.nodes:
            node.select = False
        # like adding a node from the menu: attached to the mouse. The node
        # exists before the move starts; it's paired here, not through
        # add_node's `settings` (they'd set the RNA property `portal_id`,
        # references are stored in the node's own `["portal_id"]`)
        result = bpy.ops.node.add_node(
            "INVOKE_DEFAULT", type=portals.PORTAL_OUT, use_transform=True
        )
        out = portal_in.id_data.nodes.active
        if "FINISHED" in result and out is not None and portals.is_out(out):
            references.point(out, "portal", portal_in)
        return result

    def execute(self, context):
        portal_in = node_by_id(self.node_id)
        if portal_in is None:
            return {"CANCELLED"}
        tree = portal_in.id_data
        out = tree.nodes.new(portals.PORTAL_OUT)
        out["portal_id"] = portal_in.id
        out.parent = portal_in.parent
        # right of the In, below the Outs placed there before
        x, top = portal_in.location_absolute
        portals.place(out, x + portal_in.width + portals.GAP * 2, top, away=1)
        out.mark_dirty()
        return {"FINISHED"}


# In id -> index of the Out shown last
_next_out: dict[str, int] = {}


class SNA_OT_PortalNextOut(bpy.types.Operator):
    """Show the next Portal Out of this Portal In"""

    bl_idname = "sna.portal_next_out"
    bl_label = "Next Portal Out"
    bl_options = {"REGISTER", "INTERNAL"}

    node_id: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def execute(self, context):
        portal_in = node_by_id(self.node_id)
        outs = portals.outs(portal_in) if portal_in is not None else []
        if not outs:
            return {"CANCELLED"}
        index = _next_out.get(self.node_id, -1) + 1
        index %= len(outs)
        _next_out[self.node_id] = index
        go_to_node(context, outs[index])
        return {"FINISHED"}


class SNA_OT_PortalLink(bpy.types.Operator):
    """Replace links by portals: the links between the selected nodes, or the
    links leaving the selected node(s). One Portal In per output, a Portal Out
    next to each node reading it"""

    bl_idname = "sna.portal_link"
    bl_label = "Portal Link"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _sn_editor(context) and any(
            node.select and not _is_portal(node)
            for node in context.space_data.edit_tree.nodes
        )

    def execute(self, context):
        tree = context.space_data.edit_tree
        selected = [node for node in tree.nodes if node.select]
        for node in tree.nodes:
            node.select = False
        if not portals.portal_link(tree, selected):
            for node in selected:
                node.select = True
            self.report({"INFO"}, "No links to replace")
            return {"CANCELLED"}
        tree.update()
        scheduler.request_tree(tree)
        return {"FINISHED"}


class SNA_OT_PortalDissolve(bpy.types.Operator):
    """Turn the selected portals back into links: a selected Portal In with all
    its Outs, a selected Portal Out alone (its In goes with its last Out)"""

    bl_idname = "sna.portal_dissolve"
    bl_label = "Dissolve Portal"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _sn_editor(context) and any(
            node.select and _is_portal(node)
            for node in context.space_data.edit_tree.nodes
        )

    def execute(self, context):
        tree = context.space_data.edit_tree
        portals.dissolve_nodes(
            tree, [n for n in tree.nodes if n.select and _is_portal(n)]
        )
        tree.update()
        scheduler.request_tree(tree)
        return {"FINISHED"}


def draw_menu(self, context):
    if not _sn_editor(context):
        return
    layout = self.layout
    layout.separator()
    layout.operator(SNA_OT_PortalLink.bl_idname, icon="LINKED")
    layout.operator(SNA_OT_PortalDissolve.bl_idname, icon="UNLINKED")


def draw_context_menu(self, context):
    if _sn_editor(context) and context.selected_nodes:
        draw_menu(self, context)


def register():
    bpy.types.NODE_MT_node.append(draw_menu)
    bpy.types.NODE_MT_context_menu.append(draw_context_menu)


def unregister():
    bpy.types.NODE_MT_node.remove(draw_menu)
    bpy.types.NODE_MT_context_menu.remove(draw_context_menu)
