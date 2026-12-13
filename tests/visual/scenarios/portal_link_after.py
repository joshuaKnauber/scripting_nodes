"""portal_link_before after Portal Link on the Trigger and the String."""

import importlib.util
import os

import helpers

AREA_ONLY = True


def setup():
    path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "portal_link_before.py"
    )
    spec = importlib.util.spec_from_file_location("portal_link_before", path)
    before = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(before)
    tree, nodes = before.build()
    for node in tree.nodes:
        node.select = False
    helpers.sn("src.nodes._portals").portal_link(tree, nodes)
    tree.update()
    helpers.flush()
    for node in tree.nodes:
        node.select = False
    return tree


def after(context):
    # the sidebar would cover the nodes on the right
    for area in context.window.screen.areas:
        if area.type == "NODE_EDITOR":
            area.spaces.active.show_region_ui = False
