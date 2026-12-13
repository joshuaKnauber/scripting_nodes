"""Portals: a Portal In passes what is connected to it on to its Portal Out
nodes, without a link across the tree.

They write no code. Through their pass-through hooks (`lib/sockets.py`) the
compiler follows a portal like a link, so the generated code is the code of
the directly wired graph. Name and colour live on the In: its `portal_name`
(or the name of what feeds it), its custom colour. Outs take the colour when
their sockets are synced and read the name when drawn. A label typed on
either end becomes the In's `portal_name` (`adopt_label`): the titles add an
arrow that a stored label would hide.

Data may go to any number of Outs; a flow continues in one place, so a flow
In with more than one Out continues nowhere and its Outs show an error.
"""

import bpy

from ..core import references
from ..lib.sockets import linked_ends
from ..sockets.flow.socket_flow import KIND_NAMES
from ..sockets.socket_types import FLOW_SOCKET
from ..sockets.spec import Data, Flow, Socket

PORTAL_IN = "SNA_Node_PortalIn"
PORTAL_OUT = "SNA_Node_PortalOut"
KEY = "value"

# titles: the In's arrow leads in, the Out's leads out (drawn, never stored)
ARROW = "\u279c"  # ➜, bold enough to read at header size
WIDTH, WIDTH_MIN = 120, 70

# custom node colours of portals: they tint the body (headers keep the theme's
# crimson), so no reds; hues spread around the wheel at one saturation and
# value, dark enough for white text
COLORS = (
    (0.18, 0.40, 0.44),  # teal
    (0.35, 0.18, 0.44),  # violet
    (0.18, 0.44, 0.23),  # green
    (0.44, 0.39, 0.18),  # ochre
    (0.18, 0.25, 0.44),  # blue
    (0.44, 0.28, 0.18),  # brown
    (0.33, 0.44, 0.18),  # olive
    (0.44, 0.18, 0.37),  # plum
)

# copied from the socket feeding an In to its input and its Outs' outputs
_ATTRS = ("blend_type", "is_collection", "dimension", "use_alpha")


def is_in(node) -> bool:
    return node.bl_idname == PORTAL_IN


def is_out(node) -> bool:
    return node.bl_idname == PORTAL_OUT


def outs(portal_in):
    """The Portal Out nodes of `portal_in` in its tree."""
    return [
        node
        for node in portal_in.id_data.nodes
        if is_out(node) and node.get("portal_id", "") == portal_in.id
    ]


def portal_in(portal_out, same_tree=True):
    """The In `portal_out` continues from (None if it's in another tree and
    `same_tree`)."""
    target = portal_out.resolve_reference("portal")
    if target is None or (same_tree and target.id_data != portal_out.id_data):
        return None
    return target


def is_flow(portal_in) -> bool:
    return bool(portal_in.inputs) and portal_in.inputs[0].bl_idname == FLOW_SOCKET


def source(portal_in):
    """The socket feeding `portal_in` (through reroutes and other portals),
    whatever its type, None if nothing does."""
    if not portal_in.inputs:
        return None
    ends = linked_ends(portal_in.inputs[0])
    return ends[0] if ends else None


def socket_like(socket, key=KEY):
    """Declaration of a socket of the type of `socket` (any data without)."""
    if socket is None or not getattr(socket, "is_sn", False):
        return Data(key, "Value")
    if socket.bl_idname == FLOW_SOCKET:
        return Flow(key, kind=socket.kind)
    attrs = {attr: getattr(socket, attr) for attr in _ATTRS if hasattr(socket, attr)}
    return Socket(socket.bl_idname, key, socket.name or "Value", attrs=attrs)


def default_name(portal_in) -> str:
    """Name of an In without a label: the socket feeding it (with its node
    for flows, whose sockets are named after what they do there)."""
    socket = source(portal_in)
    if socket is None:
        return "Portal"
    if socket.bl_idname != FLOW_SOCKET:
        return socket.name or "Value"
    node = (
        references.target_label(socket.node)
        if getattr(socket.node, "is_sn", False)
        else ""
    )
    node = node or socket.node.label or socket.node.name
    if not socket.name or socket.name == KIND_NAMES.get(socket.kind):
        return node  # the node's main flow
    return f"{node} › {socket.name}"


def name(portal_in) -> str:
    # a label not adopted yet (see adopt_label) is the newest name
    return portal_in.label or portal_in.portal_name or default_name(portal_in)


def adopt_label(node):
    """A label typed on a portal (F2, the sidebar) renames the portal: it
    moves to its In's `portal_name`. Blender draws a set label as it is,
    which would hide the arrow `draw_label()` adds."""
    if not node.label:
        return
    target = node if is_in(node) else portal_in(node)
    if target is None:
        return  # an Out without an In keeps its label
    if target.portal_name != node.label:
        target.portal_name = node.label
    node.label = ""


def title_in(text: str) -> str:
    return f"{ARROW} {text}"


def title_out(text: str) -> str:
    return f"{text} {ARROW}"


def pick_color(tree, exclude=None):
    """The portal colour used least by the Ins of `tree`."""
    used = [0] * len(COLORS)
    for node in tree.nodes:
        if is_in(node) and node != exclude and node.use_custom_color:
            color = tuple(round(c, 2) for c in node.color)
            if color in COLORS:
                used[COLORS.index(color)] += 1
    return COLORS[used.index(min(used))]


# -----------------------------------------------------------------------------
# Editing
# -----------------------------------------------------------------------------


def _upstream_link(portal_in):
    """The link into `portal_in` (from whatever it is: a node, a reroute, another
    portal's Out), None if it's unconnected."""
    if not portal_in.inputs:
        return None
    links = portal_in.inputs[0].links
    return links[0] if links else None


def dissolve_out(portal_out):
    """Replace `portal_out` by links from what feeds its In to what the Out
    is linked to, and remove it. Without a (same tree) In, the links are
    dropped: readers fall back to their defaults as before."""
    tree = portal_out.id_data
    target = portal_in(portal_out)
    feed = _upstream_link(target) if target is not None else None
    readers = [link.to_socket for o in portal_out.outputs for link in o.links]
    tree.nodes.remove(portal_out)
    if feed is not None:
        for reader in readers:
            tree.links.new(feed.from_socket, reader)


def dissolve(portal_in):
    """Turn a whole portal (the In and its Outs) back into links."""
    for node in outs(portal_in):
        dissolve_out(node)
    portal_in.id_data.nodes.remove(portal_in)


def dissolve_nodes(tree, nodes):
    """Dissolve the portals of `nodes`: Ins with all their Outs, Outs alone
    (an In without Outs left goes too)."""
    names = [node.name for node in nodes]  # nodes go away on the way
    for name in names:
        node = tree.nodes.get(name)
        if node is not None and is_in(node):
            dissolve(node)
    for name in names:
        node = tree.nodes.get(name)
        if node is None or not is_out(node):
            continue
        target = portal_in(node)
        dissolve_out(node)
        if target is not None and not outs(target):
            tree.nodes.remove(target)


def split_by(nodes):
    """Outs among or outside `nodes` whose In is on the other side: (Out, In)
    pairs a move of `nodes` into another tree would split."""
    inside = {node.name for node in nodes}
    tree_nodes = nodes[0].id_data.nodes if nodes else ()
    split = []
    for node in tree_nodes:
        if not is_out(node):
            continue
        target = portal_in(node)
        if target is not None and (node.name in inside) != (target.name in inside):
            split.append((node, target))
    return split


# -----------------------------------------------------------------------------
# Placement (location units: node.location; node.dimensions are scaled by the
# interface scale and only known once a node was drawn)
# -----------------------------------------------------------------------------

GAP = 40  # between a portal and the node it's attached to
MARGIN = 12  # kept free around other nodes
# a node's first output is this far below its top, sockets this far apart, the
# last input this far above its bottom (Blender's node layout)
FIRST_OUTPUT, SOCKET_STEP, LAST_INPUT = 34, 22, 15
# a portal without dimensions yet: the In's one row, the paired Out's one row
IN_HEIGHT, OUT_HEIGHT = 54, 56


def _size(node):
    """(width, height) of `node` in location units."""
    scale = bpy.context.preferences.system.ui_scale or 1.0
    if node.dimensions.x > 0:
        return node.dimensions.x / scale, node.dimensions.y / scale
    if is_in(node):
        return node.width, IN_HEIGHT
    if is_out(node) and node.get("portal_id"):
        return node.width, OUT_HEIGHT
    if node.bl_idname == "NodeReroute":
        return 16, 16
    rows = sum(s.enabled for s in node.inputs) + sum(s.enabled for s in node.outputs)
    # a header, the sockets and (a guess) one row of buttons
    return node.width, FIRST_OUTPUT + LAST_INPUT + SOCKET_STEP * max(rows, 1)


def _box(node):
    """(left, top, right, bottom) of `node`, y up."""
    width, height = _size(node)
    x, y = node.location_absolute
    return x, y, x + width, y - height


def _output_y(node, socket):
    """Height of the output `socket` of `node`."""
    outputs = [s for s in node.outputs if s.enabled and not s.hide]
    index = outputs.index(socket) if socket in outputs else 0
    if node.hide:
        return node.location_absolute.y - _size(node)[1] / 2
    return node.location_absolute.y - FIRST_OUTPUT - SOCKET_STEP * index


def _input_y(node, socket):
    """Height of the input `socket` of `node` (counted from its bottom: the
    buttons between outputs and inputs vary)."""
    inputs = [s for s in node.inputs if s.enabled and not s.hide]
    index = inputs.index(socket) if socket in inputs else 0
    _left, _top, _right, bottom = _box(node)
    if node.hide:
        return (_top + bottom) / 2
    return bottom + LAST_INPUT + SOCKET_STEP * (len(inputs) - 1 - index)


# offsets tried by `place`, nearest first: up to 600 away, 400 up or down
_SPOTS = sorted(
    ((dx * 10, dy * 10) for dx in range(61) for dy in range(-40, 41)),
    key=lambda spot: spot[0] * 0.5 + abs(spot[1]),
)


def place(node, x, top, away):
    """Put `node` at (x, top), or at the nearest spot that overlaps no other
    node: moved `away` from what it's attached to (-1 left, 1 right) or up
    or down, preferring a longer straight link to a kinked one."""
    width, height = _size(node)
    others = [
        _box(other)
        for other in node.id_data.nodes
        if other != node and other.bl_idname != "NodeFrame"
    ]

    def free(left, top):
        right, bottom = left + width, top - height
        return not any(
            left < o_right + MARGIN
            and right > o_left - MARGIN
            and top > o_bottom - MARGIN
            and bottom < o_top + MARGIN
            for o_left, o_top, o_right, o_bottom in others
        )

    for dx, dy in _SPOTS:
        if free(x + away * dx, top + dy):
            node.location_absolute = (x + away * dx, top + dy)
            return
    node.location_absolute = (x, top)  # crowded: where it belongs


def place_in(new_in, from_socket):
    """Right of the node of `from_socket`, its input level with it."""
    source_node = from_socket.node
    _left, _top, right, _bottom = _box(source_node)
    socket_y = _output_y(source_node, from_socket)
    in_offset = IN_HEIGHT - LAST_INPUT  # its one input, from its top
    place(new_in, right + GAP, socket_y + in_offset, away=1)


def place_out(out, reader):
    """Left of the node of `reader`, its output level with it."""
    node = reader.node
    left = node.location_absolute.x
    place(out, left - GAP - _size(out)[0], _input_y(node, reader) + FIRST_OUTPUT, -1)


def make_portal(tree, from_socket, readers):
    """An In linked from `from_socket` and an Out per reader node, linked to
    `readers` (sockets) instead of `from_socket`. Returns (In, [Outs])."""
    source_node = from_socket.node
    new_in = tree.nodes.new(PORTAL_IN)
    new_in.parent = source_node.parent
    new_in.select = True
    for link in list(from_socket.links):
        if link.to_socket in readers:
            tree.links.remove(link)
    tree.links.new(from_socket, new_in.inputs[0])
    new_in.sync_sockets()  # the type of `from_socket`
    place_in(new_in, from_socket)

    new_outs, by_node = [], {}
    for reader in readers:
        node = reader.node
        out = by_node.get(node.as_pointer())
        if out is None:
            out = by_node[node.as_pointer()] = tree.nodes.new(PORTAL_OUT)
            references.point(out, "portal", new_in)  # syncs its sockets
            out.parent = node.parent
            place_out(out, reader)
            out.select = True
            new_outs.append(out)
        tree.links.new(out.outputs[0], reader)
    return new_in, new_outs


def portal_links(tree, nodes):
    """The links Portal Link replaces: the links between `nodes`, or, if
    there are none, the links leaving them. Links of portals stay."""
    names = {node.name for node in nodes if not is_in(node) and not is_out(node)}
    usable = [
        link
        for link in tree.links
        if not (is_in(link.to_node) or is_out(link.from_node))
        and link.from_node.bl_idname != "NodeFrame"
    ]
    between = [
        link
        for link in usable
        if link.from_node.name in names and link.to_node.name in names
    ]
    if between:
        return between
    return [
        link
        for link in usable
        if link.from_node.name in names and link.to_node.name not in names
    ]


def portal_link(tree, nodes):
    """Replace `portal_links(tree, nodes)` by portals: an In per output, an
    Out per node reading it. Returns the new portals [(In, [Outs])]."""
    sources = {}  # output pointer -> (output, readers)
    for link in portal_links(tree, nodes):
        entry = sources.setdefault(
            link.from_socket.as_pointer(), (link.from_socket, [])
        )
        entry[1].append(link.to_socket)
    return [
        make_portal(tree, from_socket, readers)
        for from_socket, readers in sources.values()
    ]
