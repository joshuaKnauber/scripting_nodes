"""Picking a built-in icon: sna.pick_icon opens a popup with a search field
and a grid of all icons (sockets/ui/icon_picker.py), sna.set_icon is each
icon's button.

The owner of the icon (socket, interface socket, node, enum item) comes from
the `sna_icon_owner` context pointer of the button that opens the popup
(lib/icons.draw_icon_picker), in a node and in the sidebar alike. It's kept as
an address (data-block + path) while the popup is open: Python references to
it can go stale.
"""

import bpy

from ...lib.icons import owner_address, readable_name, resolve_address
from ..ui import icon_picker as ui


class _IconTarget:
    """Where a picked name goes: `prop_name` of the struct at an address."""

    prop_name: bpy.props.StringProperty(options={"SKIP_SAVE", "HIDDEN"})
    id_type: bpy.props.StringProperty(options={"SKIP_SAVE", "HIDDEN"})
    id_name: bpy.props.StringProperty(options={"SKIP_SAVE", "HIDDEN"})
    path: bpy.props.StringProperty(options={"SKIP_SAVE", "HIDDEN"})

    def address_from_context(self, context):
        owner = getattr(context, "sna_icon_owner", None)
        if owner is not None:
            self.id_type, self.id_name, self.path = owner_address(owner)

    def owner(self):
        owner = resolve_address(self.id_type, self.id_name, self.path)
        if owner is None or not hasattr(owner, self.prop_name):
            return None
        return owner


def _reset_page(self, context):
    self.page = 1


class SNA_OT_PickIcon(_IconTarget, bpy.types.Operator):
    """Pick one of Blender's icons"""

    bl_idname = "sna.pick_icon"
    bl_label = "Icon"
    bl_options = {"INTERNAL"}

    search: bpy.props.StringProperty(
        name="Search",
        description="Only show icons with these words in their name",
        options={"TEXTEDIT_UPDATE", "SKIP_SAVE"},
        update=_reset_page,
    )
    page: bpy.props.IntProperty(name="Page", default=1, min=1, options={"SKIP_SAVE"})
    # the grid's size, fit to the window when it opens
    columns: bpy.props.IntProperty(default=ui.COLUMNS, options={"SKIP_SAVE", "HIDDEN"})
    rows: bpy.props.IntProperty(default=ui.ROWS, options={"SKIP_SAVE", "HIDDEN"})

    def invoke(self, context, event):
        self.address_from_context(context)
        if self.owner() is None:
            return {"CANCELLED"}
        self.columns, self.rows = ui.grid_size(context)
        self.page = ui.page_of(self, getattr(self.owner(), self.prop_name))
        return context.window_manager.invoke_popup(self, width=ui.width(self.columns))

    def draw(self, context):
        ui.draw(self, self.layout)

    def execute(self, context):
        return {"FINISHED"}  # the popup's buttons do the work


def _close_popup(context):
    """Close the popup: Blender's popups stay open after their buttons run.
    Setting the window's screen again closes them (as Blender's Icon Viewer
    does)."""
    window = context.window
    if window is not None and window.screen is not None:
        window.screen = window.screen


class SNA_OT_SetIcon(_IconTarget, bpy.types.Operator):
    """Use this icon"""

    bl_idname = "sna.set_icon"
    bl_label = "Set Icon"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    icon: bpy.props.StringProperty(options={"SKIP_SAVE"})  # "": no icon

    @classmethod
    def description(cls, context, properties):
        if not properties.icon:
            return "No icon"
        return f"{readable_name(properties.icon)}\n{properties.icon}"

    def invoke(self, context, event):
        # from the popup: the owner is a context pointer of the grid
        self.address_from_context(context)
        result = self.execute(context)
        _close_popup(context)
        return result

    def execute(self, context):
        owner = self.owner()
        if owner is None:
            return {"CANCELLED"}
        if getattr(owner, self.prop_name) != self.icon:
            setattr(owner, self.prop_name, self.icon)
        return {"FINISHED"}
