"""Draws the icon picker popup (sna.pick_icon): a search field, a grid of
icon buttons (sna.set_icon, the name in the tooltip) in pages that fit the
window, and the picked icon with its name. Wide icons (keyboard keys, the
logo) come last, in cells twice as wide; pages count rows, not icons."""

from ...lib.icons import icon_cells, is_builtin, readable_name, search_icons

COLUMNS = 32  # at most
ROWS = 20  # per page, when the window can't tell
CELL = 24  # size of an icon button, unscaled pixels
SCALE = CELL / 20  # buttons are a unit (20) wide and high
CHROME = 150  # search, footer and margins, unscaled pixels
MARGIN = 30  # the popup's padding


def grid_size(context):
    """(columns, rows per page) that fit the window."""
    window = context.window
    if window is None:
        return COLUMNS, ROWS
    system = context.preferences.system
    # window sizes are in points on macOS (pixel_size 2 on Retina screens)
    scale = system.ui_scale / system.pixel_size
    columns = int((window.width / scale - 2 * MARGIN) // CELL)
    rows = int((window.height / scale - CHROME) // CELL)
    return max(8, min(COLUMNS, columns)), max(4, rows)


def grid_rows(names, columns):
    """`names` as rows of the grid: [(cells, [names])], `cells` the width of
    each icon's cell. Square icons first, `columns` a row, then the wider
    ones, narrowest first, as many as fit a row."""
    rows = []
    for cells in sorted({icon_cells(name) for name in names}):
        group = [name for name in names if icon_cells(name) == cells]
        per_row = max(1, columns // cells)
        rows += [(cells, group[i : i + per_row]) for i in range(0, len(group), per_row)]
    return rows


def pages(op, names):
    """The rows of `names`, split into pages of `op.rows` rows."""
    rows = grid_rows(names, op.columns)
    return [rows[i : i + op.rows] for i in range(0, len(rows), op.rows)] or [[]]


def page_of(op, name):
    """The page showing icon `name` when nothing is searched."""
    for number, page in enumerate(pages(op, search_icons("")), start=1):
        if any(name in row for _wide, row in page):
            return number
    return 1


def width(columns):
    return columns * CELL + MARGIN


def draw(op, layout):
    owner = op.owner()
    if owner is None:
        layout.label(text="Nothing to pick an icon for anymore", icon="ERROR")
        return
    current = getattr(owner, op.prop_name)
    layout.context_pointer_set("sna_icon_owner", owner)

    top = layout.row(align=True)
    top.activate_init = True  # type to search right away
    top.prop(op, "search", text="", icon="VIEWZOOM")

    names = search_icons(op.search)
    all_pages = pages(op, names)
    page = min(op.page, len(all_pages))

    grid = layout.column(align=True)
    if not names:
        grid.label(text="No icon has these words in its name")
    previous = 1
    for cells, chunk in all_pages[page - 1]:
        if cells != previous:
            grid.separator(factor=0.5)  # the wide icons: a section of their own
        previous = cells
        row = grid.row(align=True)
        # icon-only buttons don't stretch: they're one unit wide
        row.scale_y = SCALE
        row.scale_x = SCALE * cells
        for name in chunk:
            picked = name == current
            button = row.operator(
                "sna.set_icon", text="", icon=name, emboss=picked, depress=picked
            )
            button.icon = name
            button.prop_name = op.prop_name
        for _ in range(op.columns // cells - len(chunk)):
            row.label(text="")  # keeps the last row's buttons square

    bottom = layout.row()
    picked = bottom.row(align=True)
    if not current:
        picked.label(text="No icon", icon="NONE")
    elif is_builtin(current):
        text = f"{readable_name(current)}  ({current})"
        if icon_cells(current) == 1:
            picked.label(text=text, icon=current)
        else:  # in a cell of its own: it would run into the text
            icon = picked.row()
            icon.ui_units_x = icon_cells(current)
            icon.label(text="", icon=current)
            picked.label(text=text)
    else:
        picked.label(text=f"{current} (not in this Blender)", icon="QUESTION")
    right = bottom.row(align=True)
    right.alignment = "RIGHT"
    right.label(text=f"{len(names)} icons")
    if len(all_pages) > 1:
        right.prop(op, "page", text="Page")
        right.label(text=f"of {len(all_pages)}")
    none = right.operator("sna.set_icon", text="No Icon", depress=not current)
    none.icon = ""
    none.prop_name = op.prop_name
