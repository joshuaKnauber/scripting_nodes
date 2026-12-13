"""Blender's built-in icons, and the button that picks one.

Built-in icons are stored by name ("MESH_DATA"): their numbers change between
Blender versions. Generated code turns names into numbers when it runs.

    draw_icon_picker(layout, socket, "value")

The button opens a popup with a grid of all icons (sockets/ops/icon_picker.py).
"""

import bpy

_names = None
_name_set = None
_browsable = None

# Icons that draw nothing or a placeholder glyph: left out of the grid (like
# Blender's Icon Viewer does). Names starting with "BLANK" too.
_PLACEHOLDERS = {"NONE", "CHAR_NOTDEF", "CHAR_REPLACEMENT"}


def builtin_icons() -> list[str]:
    """Names of all built-in icons, "NONE" first."""
    global _names, _name_set
    if _names is None:
        icon = bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"]
        _names = [item.identifier for item in icon.enum_items]
        _name_set = set(_names)
    return _names


def is_builtin(name: str) -> bool:
    builtin_icons()
    return name in _name_set


def readable_name(name: str) -> str:
    """ "AUTOMERGE_OFF" -> "Automerge Off"."""
    return name.replace("_", " ").title()


def browsable_icons() -> list[str]:
    """The icons worth showing in the picker's grid: all built-in icons
    without blank and placeholder ones, in Blender's order."""
    global _browsable
    if _browsable is None:
        _browsable = [
            name
            for name in builtin_icons()
            if name not in _PLACEHOLDERS and not name.startswith("BLANK")
        ]
    return _browsable


# Icons drawn wider than a square cell, in cells (square ones take 1):
# keyboard keys with a word or two characters on them, the numpad keys, the
# large logo. The picker draws them last, in cells that wide.
_WIDE = {
    "BLENDER_LOGO_LARGE": 4,
    **{f"EVENT_F{n}": 2 for n in range(10, 25)},
    **{
        f"EVENT_{key}": 2
        for key in (
            "ESC PAGEUP PAGEDOWN SPACEKEY PAUSE INSERT HOME END APP DEL HYPER BACKSPACE"
        ).split()
    },
    # the key caps of the status bar
    **{
        f"KEY_{key}{filled}": 2
        for key in ("BACKSPACE", "EMPTY2", "EMPTY3")
        for filled in ("", "_FILLED")
    },
}


def icon_cells(name: str) -> int:
    """How many square cells icon `name` needs to be drawn whole."""
    if name.startswith("EVENT_PAD") and "_PAD_" not in name:
        return 2  # a numpad mark and the key
    return _WIDE.get(name, 1)


def search_icons(text: str) -> list[str]:
    """Browsable icons with all words of `text` in their name, ignoring case;
    "automerge off", "AUTOMERGE_OFF" and "off auto" all find AUTOMERGE_OFF."""
    words = text.lower().replace("_", " ").split()
    if not words:
        return browsable_icons()
    return [
        name
        for name in browsable_icons()
        if all(word in name.lower().replace("_", " ") for word in words)
    ]


def draw_icon_picker(layout, owner, prop, show_name=False):
    """A button showing the icon named by `owner.<prop>` that opens a popup
    with all built-in icons (sna.pick_icon)."""
    name = getattr(owner, prop)
    if not name:
        icon, text = "NONE", "None"
    else:
        # QUESTION: an icon of another Blender version
        icon = name if is_builtin(name) else "QUESTION"
        text = name if show_name else ""
    row = layout.row(align=True)
    row.context_pointer_set("sna_icon_owner", owner)
    row.operator("sna.pick_icon", text=text, icon=icon).prop_name = prop
    return row


# -----------------------------------------------------------------------------
# Finding the owner again
# -----------------------------------------------------------------------------

_ID_COLLECTIONS = {"SCENE": "scenes", "NODETREE": "node_groups"}


def owner_address(owner) -> tuple[str, str, str]:
    """(id type, id name, path) of a struct of a scene or node tree, so an
    operator can find it again after a popup (Python references to it can go
    stale meanwhile)."""
    data = owner.id_data
    id_type = "SCENE" if isinstance(data, bpy.types.Scene) else "NODETREE"
    try:
        path = owner.path_from_id()
    except ValueError:
        # path_from_id() doesn't work for collection items of nodes
        path = _path_in_nodes(owner)
    return id_type, data.name, path


def resolve_address(id_type: str, id_name: str, path: str):
    """The struct at an address from owner_address, None if it's gone."""
    ids = getattr(bpy.data, _ID_COLLECTIONS.get(id_type, ""), None)
    data = ids.get(id_name) if ids is not None and id_name else None
    if data is None:
        return None
    if not path:
        return data
    try:
        return data.path_resolve(path)
    except ValueError:
        return None


def _path_in_nodes(owner, depth=3):
    """The path of `owner` inside a node of its tree, found by walking the
    nodes' own (Python-defined) collections and pointers."""
    pointer = owner.as_pointer()
    for node in getattr(owner.id_data, "nodes", ()):
        base = f'nodes["{bpy.utils.escape_identifier(node.name)}"]'
        path = _search(node, base, pointer, depth)
        if path is not None:
            return path
    raise ValueError(f"{owner!r} isn't inside a node")


def _search(struct, path, pointer, depth):
    if depth == 0:
        return None
    for prop in struct.bl_rna.properties:
        if not prop.is_runtime or prop.type not in {"COLLECTION", "POINTER"}:
            continue
        value = getattr(struct, prop.identifier)
        if prop.type == "POINTER":
            if value is None or isinstance(value, bpy.types.ID):
                continue
            children = [(f"{path}.{prop.identifier}", value)]
        else:
            children = [
                (f"{path}.{prop.identifier}[{i}]", item) for i, item in enumerate(value)
            ]
        for child_path, child in children:
            if child.as_pointer() == pointer:
                return child_path
            found = _search(child, child_path, pointer, depth - 1)
            if found is not None:
                return found
    return None
