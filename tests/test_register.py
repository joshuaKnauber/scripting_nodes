"""The addon registers cleanly and can be toggled repeatedly."""

import unittest

import bpy
import helpers


class RegisterTest(unittest.TestCase):
    def test_all_classes_registered(self):
        auto_load = helpers.sn("auto_load")
        missing = [
            cls.__name__
            for cls in auto_load.ordered_classes
            if not getattr(cls, "is_registered", False)
        ]
        self.assertEqual(missing, [], "classes failed to register")

    def test_toggle(self):
        for _ in range(2):
            helpers.disable_addon()
            self.assertFalse(hasattr(bpy.types.Scene, "sna"))
            helpers.enable_addon()
            self.assertTrue(hasattr(bpy.types.Scene, "sna"))
        self.test_all_classes_registered()

    def test_toggle_unloads_the_live_addon(self):
        # nothing keeps it up to date, and the saved preferences mustn't list it
        import sys

        helpers.reset_file()
        tree = helpers.new_tree("Main")
        helpers.add_node(tree, "SNA_Node_Preferences")
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()
        module = helpers.sn("src.core.runtime").loaded_module()
        self.assertIn(module, bpy.context.preferences.addons)
        helpers.disable_addon()
        try:
            self.assertNotIn(module, bpy.context.preferences.addons)
            mod = sys.modules.get(module)
            self.assertFalse(getattr(mod, "__addon_enabled__", False))
        finally:
            helpers.enable_addon()
        helpers.flush()
        runtime = helpers.sn("src.core.runtime")
        self.assertEqual(runtime.loaded_module(), module)
        self.assertTrue(runtime.is_loaded(module))
        self.assertIn(module, bpy.context.preferences.addons)
        self.assertIsNone(helpers.sn("src.core.errors").addon_error)
        for tree in list(bpy.data.node_groups):
            bpy.data.node_groups.remove(tree)
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()

    def test_node_count(self):
        # sanity check that node discovery works at all
        self.assertGreater(len(helpers.node_classes()), 80)
