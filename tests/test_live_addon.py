"""The live add-on in Blender's add-on list (core/runtime.py,
handlers/events/live_addon.py): entries saved with the user preferences are
cleaned up, and unticking or uninstalling it in Preferences > Add-ons doesn't
break the next rebuild."""

import os
import shutil
import unittest

import addon_utils
import bpy
import helpers

ADDONS = bpy.utils.user_resource("SCRIPTS", path="addons")


def runtime():
    return helpers.sn("src.core.runtime")


def errors():
    return helpers.sn("src.core.errors")


def write_addon(module, marker):
    """An add-on in the user's scripts/addons, with the runtime's marker file
    (a generated one) or without (the user's own)."""
    path = os.path.join(ADDONS, module)
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, "__init__.py"), "w") as f:
        f.write(
            f"bl_info = {{'name': {module!r}, 'blender': (5, 0, 0)}}\n"
            "def register(): pass\n"
            "def unregister(): pass\n"
        )
    if marker:
        with open(os.path.join(path, runtime().MARKER), "w") as f:
            f.write("generated\n")
    return path


def enabled_by_blender(module):
    """Like Blender at startup: enabled from the saved preferences."""
    addon_utils.modules_refresh()
    mod = addon_utils.enable(module, default_set=True)
    assert mod is not None, module
    bpy.context.preferences.is_dirty = False


def listed(module):
    return module in bpy.context.preferences.addons


class LiveAddonTest(unittest.TestCase):
    def setUp(self):
        helpers.reset_file()
        bpy.context.scene.sna.addon.addon_name = "Live Test"
        self.tree = helpers.new_tree("Main")
        self.prefs = helpers.add_node(self.tree, "SNA_Node_Preferences")
        prop = helpers.add_property(
            "Amount", "INTEGER", owner=self.prefs, default_int=2
        )
        header = helpers.add_node(self.tree, "SNA_Node_AddToHeader")
        header.target = "VIEW3D_HT_header"
        field = helpers.add_node(self.tree, "SNA_Node_NumberField")
        helpers.link(self.tree, header.outputs[0], field.inputs[0])
        helpers.pick_property(field, prop)
        self.module = runtime().loaded_module()
        self.assertLive()
        self.extra = []  # add-on folders made by a test

    def tearDown(self):
        for module in self.extra:
            if runtime().is_loaded(module):
                addon_utils.disable(module, default_set=True)
            while listed(module):
                bpy.context.preferences.addons.remove(
                    bpy.context.preferences.addons[module]
                )
            shutil.rmtree(os.path.join(ADDONS, module), ignore_errors=True)
            persistence = helpers.sn("src.core.persistence")
            if module in persistence.persisted_modules():
                persistence.track("test-" + module, module, False)
        for tree in list(bpy.data.node_groups):
            bpy.data.node_groups.remove(tree)
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()

    def assertLive(self):
        """Loaded by the runtime, listed, its preferences registered once,
        no errors anywhere."""
        module = self.module
        self.assertTrue(runtime().is_loaded(module))
        self.assertTrue(listed(module))
        self.assertIsNotNone(bpy.context.preferences.addons[module].preferences)
        registered = [
            cls
            for cls in bpy.types.AddonPreferences.__subclasses__()
            if cls.__module__.split(".")[0] == module and cls.is_registered
        ]
        self.assertEqual(len(registered), 1)
        self.assertIsNone(errors().addon_error)
        for node in self.tree.nodes:
            self.assertIsNone(errors().node_message(node.id), node.name)

    def rebuild(self):
        self.prefs.mark_dirty()
        helpers.sn("src.core.scheduler").request_full()
        helpers.flush()

    # -- entries saved with the user preferences -------------------------------

    def test_saved_entries_are_unloaded_on_load(self):
        stale, own, persisted = "sna_stale_test", "sna_users_own", "sna_kept_test"
        self.extra += [stale, own, persisted]
        write_addon(stale, marker=True)
        write_addon(own, marker=False)
        write_addon(persisted, marker=True)
        helpers.sn("src.core.persistence").track("test-" + persisted, persisted, True)
        for module in self.extra:
            enabled_by_blender(module)
        # load_post (as at startup, after Blender enabled the saved add-ons)
        helpers.reset_file()
        self.assertFalse(runtime().is_loaded(stale))
        self.assertFalse(listed(stale))
        # saved like that (auto-save on quit, Save Preferences)
        self.assertTrue(bpy.context.preferences.is_dirty)
        # a user's add-on (no marker) stays
        self.assertTrue(runtime().is_loaded(own))
        self.assertTrue(listed(own))
        # a persisted one stays loaded, but isn't saved with the preferences
        self.assertTrue(runtime().is_loaded(persisted))
        self.assertTrue(listed(persisted))
        runtime().unlist_all()
        self.assertFalse(listed(persisted))
        self.assertTrue(runtime().is_loaded(persisted))
        self.assertTrue(listed(own))

    def test_own_addons_are_not_unloaded(self):
        # the live add-on of a persisted file, and this file's
        self.assertTrue(bpy.context.scene.sna.addon.addon_uid)
        dirty = bpy.context.preferences.is_dirty
        runtime().unload_stale()
        self.assertLive()
        self.assertEqual(bpy.context.preferences.is_dirty, dirty)

    def test_quitting_unlists_but_keeps_loaded(self):
        runtime().unlist_all()
        self.assertFalse(listed(self.module))
        self.assertTrue(runtime().is_loaded(self.module))
        self.rebuild()
        self.assertLive()

    # disabling Scripting Nodes unloads it: test_register.py (toggling there,
    # after the other tests)

    # -- the user's controls in Preferences > Add-ons ---------------------------

    def test_unticked_then_rebuilt(self):
        bpy.ops.preferences.addon_disable(module=self.module)
        self.assertFalse(runtime().is_loaded(self.module))
        self.assertFalse(listed(self.module))
        self.rebuild()
        self.assertLive()

    def test_ticked_again_then_rebuilt(self):
        bpy.ops.preferences.addon_disable(module=self.module)
        bpy.ops.preferences.addon_enable(module=self.module)
        self.assertLive()
        self.rebuild()
        self.assertLive()
        # a changed graph reloads it from the runtime again
        self.prefs.properties[0].default_int = 4
        helpers.flush()
        self.assertLive()
        self.assertEqual(
            bpy.context.preferences.addons[self.module].preferences.amount, 4
        )

    def test_uninstalled_then_rebuilt(self):
        # what preferences.addon_remove does (its execute() needs an area)
        path = runtime().folder(self.module)
        addon_utils.disable(self.module, default_set=True)
        shutil.rmtree(path)
        addon_utils.modules_refresh()
        self.assertFalse(runtime().is_loaded(self.module))
        self.rebuild()
        self.assertTrue(os.path.isfile(os.path.join(path, "__init__.py")))
        self.assertLive()

    def test_warning_in_the_addon_list(self):
        mod = next(
            m for m in addon_utils.modules(refresh=False) if m.__name__ == self.module
        )
        self.assertEqual(
            addon_utils.module_bl_info(mod)["warning"],
            helpers.sn("src.core.metadata").LIVE_WARNING,
        )


if __name__ == "__main__":
    unittest.main()
