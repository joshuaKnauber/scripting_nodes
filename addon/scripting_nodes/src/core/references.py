"""Node-to-node references.

A field that points at another node is declared as an annotation:

    class SNA_Node_GetVariable(ScriptingBaseNode, bpy.types.Node):
        var: Reference(VARIABLE_NODES, name="Variable")

`install()` turns it into two properties:
  - `var_id` (hidden) stores the target's node id, so renaming the target or
    its tree never breaks the reference
  - `var` shows the target's label; writing a label picks that node. Its
    `search` callback lists the candidates in Blender's search field.

A deleted target leaves its id in place: undo brings the reference back, the
field draws as missing until then.
"""

import bpy

from ..lib.trees import node_by_id, scripting_node_trees, sn_nodes

ID_SUFFIX = "_id"


class Reference:
    """Declaration of a reference field.

    types: allowed bl_idnames of the target.
    filter: optional `filter(owner, target) -> bool` to narrow the
        candidates further (e.g. only local variables of the owner's tree).
    follow_copies: a copy pointing at a node copied in the same step points
        at that copy, also within one tree (Ctrl+D of a portal pair). By
        default only copies into another tree do (see `remap_copies`).
    """

    def __init__(
        self, types, *, name="", description="", filter=None, follow_copies=False
    ):
        self.types = frozenset(types)
        self.name = name
        self.description = description
        self.filter = filter
        self.follow_copies = follow_copies

    def allows(self, owner, target) -> bool:
        if target is None or target.bl_idname not in self.types:
            return False
        return self.filter is None or bool(self.filter(owner, target))

    def candidates(self, owner):
        """Nodes this field may point at, in tree order."""
        return [
            node
            for tree in scripting_node_trees()
            for node in sn_nodes(tree)
            if self.allows(owner, node)
        ]

    def choices(self, owner):
        """(label, node) of every candidate."""
        return [
            (self.label(owner.id_data, node), node) for node in self.candidates(owner)
        ]

    def label(self, owner_tree, target) -> str:
        """Text shown for `target`: its label, with the tree when it lives in
        another tree, with the node name when another node of the allowed
        types in its tree has the same label."""
        text = target_label(target)
        tree = target.id_data
        for node in tree.nodes:
            if (
                node != target
                and node.bl_idname in self.types
                and target_label(node) == text
            ):
                text = f"{text} [{target.name}]"
                break
        if tree != owner_tree:
            text = f"{text} ({tree.name})"
        return text

    def properties(self, attr):
        """(visible property, hidden id property) for field `attr`."""
        key = attr + ID_SUFFIX
        field = self

        def get(owner):
            target = node_by_id(owner.get(key, ""))
            if target is None:
                return ""
            return field.label(owner.id_data, target)

        def set(owner, value):
            if not value:
                owner[key] = ""
                return
            for text, node in field.choices(owner):
                if text == value:
                    owner[key] = node.id
                    return
            # text that isn't a candidate keeps the current target

        def search(owner, context, edit_text):
            return [(text, node.bl_label) for text, node in field.choices(owner)]

        visible = bpy.props.StringProperty(
            name=self.name,
            description=self.description,
            get=get,
            set=set,
            search=search,
            update=_changed,
        )
        return visible, bpy.props.StringProperty(options={"HIDDEN"})


def target_label(node) -> str:
    """Name of a node as a reference target (see `reference_label`)."""
    label = getattr(node, "reference_label", None)
    return label() if label else node.label or node.name


def _changed(owner, context):
    owner.mark_dirty()


# ---------------------------------------------------------------------------
# Declaration
# ---------------------------------------------------------------------------


def install(cls):
    """Replace `Reference` annotations of `cls` and its mixins by properties
    and set `cls.sn_references` = {attr: Reference}."""
    fields = {}
    for base in reversed(cls.__mro__):
        annotations = base.__dict__.get("__annotations__")
        if not annotations or base.__module__.startswith("bpy"):
            continue
        own = base.__dict__.get("_sn_reference_fields")
        if own is None:
            own = {}
            for attr, value in list(annotations.items()):
                if isinstance(value, Reference):
                    visible, hidden = value.properties(attr)
                    annotations[attr] = visible
                    annotations[attr + ID_SUFFIX] = hidden
                    own[attr] = value
            base._sn_reference_fields = own
        fields.update(own)
    cls.sn_references = fields


def fields(owner) -> dict:
    return getattr(type(owner), "sn_references", {})


# ---------------------------------------------------------------------------
# Reading and writing
# ---------------------------------------------------------------------------


def target_id(owner, attr) -> str:
    return owner.get(attr + ID_SUFFIX, "")


def resolve(owner, attr):
    """The node field `attr` of `owner` points to, or None."""
    return node_by_id(target_id(owner, attr))


def is_missing(owner, attr) -> bool:
    """True if the field points at a node that doesn't exist (anymore)."""
    return bool(target_id(owner, attr)) and resolve(owner, attr) is None


def point(owner, attr, target):
    """Point field `attr` of `owner` at `target` (None clears it).
    Raises ValueError if `target` isn't a valid choice."""
    field = fields(owner)[attr]
    if target is not None and not field.allows(owner, target):
        raise ValueError(
            f"{target.bl_idname} '{target.name}' can't be used for {attr!r}"
        )
    owner[attr + ID_SUFFIX] = target.id if target is not None else ""
    _changed(owner, None)


# ---------------------------------------------------------------------------
# Usages
# ---------------------------------------------------------------------------

# {target node/tree id: [(user node id, attr)]}, rebuilt lazily after every
# rebuild of the addon (see `invalidate`)
_users = None


def invalidate():
    global _users
    _users = None


def _collect_users():
    users = {}
    for tree in scripting_node_trees():
        for node in sn_nodes(tree):
            for attr in fields(node):
                target = target_id(node, attr)
                if target:
                    users.setdefault(target, []).append((node.id, attr))
    return users


def users(target):
    """Nodes referencing node `target`: [(user node, attr)]."""
    global _users
    if _users is None:
        _users = _collect_users()
    result = []
    for node_id, attr in _users.get(target.id, ()):
        node = node_by_id(node_id)
        if node is not None:
            result.append((node, attr))
    return result


# ---------------------------------------------------------------------------
# Copies
# ---------------------------------------------------------------------------


def remap_copies(tree, copies):
    """Point references of copied nodes at copies made in the same step.

    `copies` maps original node id -> copy id for nodes copied into `tree`
    (pasted, duplicated with their tree, ...). A copied node referencing a
    node outside `tree` that was copied along now references the copy;
    references within the tree (e.g. Ctrl+D next to the original) stay,
    unless the field follows copies (`Reference(follow_copies=True)`).
    """
    copied = set(copies.values())
    for node in sn_nodes(tree):
        if node.id not in copied:
            continue
        for attr, field in fields(node).items():
            old = target_id(node, attr)
            new = copies.get(old)
            if new is None:
                continue
            original = node_by_id(old)
            if field.follow_copies or original is None or original.id_data != tree:
                node[attr + ID_SUFFIX] = new
