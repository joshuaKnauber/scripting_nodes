"""Following links between sockets.

Some nodes only pass a connection on and write no code: Blender's reroutes and
nodes with pass-through hooks (portals). Every walk along links goes through
them, so the compiler sees the graph as if they were links:

    node.pass_upstream()    input sockets to continue from when a walk going
                            upstream reaches one of the node's outputs
    node.pass_downstream()  output sockets to continue with when a walk going
                            downstream reaches one of the node's inputs

Both are duck-typed (this module imports nothing from the add-on). A hook
returning an empty list ends the walk there, like an unconnected reroute.
"""


def upstream_sockets(node):
    """Input sockets a walk going upstream continues from at `node`, None if
    `node` isn't a pass-through node."""
    if node.bl_idname == "NodeReroute":
        return [node.inputs[0]]
    hook = getattr(node, "pass_upstream", None)
    return list(hook()) if hook is not None else None


def downstream_sockets(node):
    """Output sockets a walk going downstream continues with at `node`, None
    if `node` isn't a pass-through node."""
    if node.bl_idname == "NodeReroute":
        return [node.outputs[0]]
    hook = getattr(node, "pass_downstream", None)
    return list(hook()) if hook is not None else None


def _link_is_usable(link):
    """A link is usable iff both endpoints carry compatible socket_type
    (or one is a reroute, which is type-agnostic) and Blender hasn't
    flagged it as muted/invalid. Skipping invalid links here is what
    breaks the program<->data recursion when a user drops the wrong
    kind of node into a flow.
    """
    if getattr(link, "is_muted", False):
        return False
    if not getattr(link, "is_valid", True):
        return False
    from_type = getattr(link.from_socket, "socket_type", None)
    to_type = getattr(link.to_socket, "socket_type", None)
    # Reroute - no socket_type attr - assume usable; chain ends are checked
    # by the next hop's link validation.
    if from_type is None or to_type is None:
        return True
    return from_type == to_type


def _type_guard(socket, sockets):
    """Endpoint type guard - catches mismatches that pass through reroutes
    and portals (per-link check can't tell)."""
    src_type = getattr(socket, "socket_type", None)
    if src_type is None:
        return sockets
    return [s for s in sockets if getattr(s, "socket_type", None) == src_type]


def to_sockets(socket, _seen=None):
    """Sockets `socket`'s usable links end at, through pass-through nodes."""
    seen = set() if _seen is None else _seen
    sockets = []
    for link in socket.links:
        if not _link_is_usable(link):
            continue
        through = downstream_sockets(link.to_node)
        if through is None:
            sockets.append(link.to_socket)
            continue
        key = link.to_node.as_pointer()
        if key in seen:
            continue  # a cycle through pass-through nodes
        seen.add(key)
        for output in through:
            sockets.extend(to_sockets(output, seen))
    return _type_guard(socket, sockets)


def to_socket(socket):
    sockets = to_sockets(socket)
    return sockets[0] if sockets else None


def to_nodes(socket):
    sockets = to_sockets(socket)
    return [socket.node for socket in sockets]


def to_node(socket):
    nodes = to_nodes(socket)
    return nodes[0] if nodes else None


def from_sockets(socket, _seen=None):
    """Sockets `socket`'s usable links start at, through pass-through nodes."""
    seen = set() if _seen is None else _seen
    sockets = []
    for link in socket.links:
        if not _link_is_usable(link):
            continue
        through = upstream_sockets(link.from_node)
        if through is None:
            sockets.append(link.from_socket)
            continue
        key = link.from_node.as_pointer()
        if key in seen:
            continue  # a cycle through pass-through nodes
        seen.add(key)
        for input in through:
            sockets.extend(from_sockets(input, seen))
    return _type_guard(socket, sockets)


def from_socket(socket):
    sockets = from_sockets(socket)
    return sockets[0] if sockets else None


def from_nodes(socket):
    sockets = from_sockets(socket)
    return [socket.node for socket in sockets]


def from_node(socket):
    nodes = from_nodes(socket)
    return nodes[0] if nodes else None


def linked_ends(socket, _seen=None):
    """Sockets at the other ends of `socket`'s links, through pass-through
    nodes, muted links and mismatching types included (for reading what a
    socket is connected to before types and kinds are synced)."""
    seen = set() if _seen is None else _seen
    ends = []
    for link in socket.links:
        other = link.to_socket if socket.is_output else link.from_socket
        node = other.node
        through = (
            downstream_sockets(node) if socket.is_output else upstream_sockets(node)
        )
        if through is None:
            ends.append(other)
            continue
        if node.as_pointer() in seen:
            continue
        seen.add(node.as_pointer())
        for next_socket in through:
            ends.extend(linked_ends(next_socket, seen))
    return ends


def dynamic_socket_by_label(node, label, is_output):
    for socket in node.outputs if is_output else node.inputs:
        if socket.label == label and socket.is_dynamic:
            return socket
    return None


def socket_index(node, socket):
    for i, s in enumerate(node.outputs if socket.is_output else node.inputs):
        if s == socket:
            return i
    return -1
