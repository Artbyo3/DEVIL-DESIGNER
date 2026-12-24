import ast
import unittest
from pathlib import Path

from devil_designer.canvas import pointer_in_region


ROOT = Path(__file__).resolve().parents[1]


class NativeHostTests(unittest.TestCase):
    def test_pointer_in_region_covers_window_pixels(self):
        self.assertTrue(pointer_in_region(10, 20, 10, 20, 100, 50))
        self.assertTrue(pointer_in_region(109, 69, 10, 20, 100, 50))
        self.assertFalse(pointer_in_region(110, 40, 10, 20, 100, 50))
        self.assertFalse(pointer_in_region(40, 70, 10, 20, 100, 50))
        self.assertFalse(pointer_in_region(9, 20, 10, 20, 100, 50))

    def test_native_module_declares_workspace_header_panel_tools_and_operators(self):
        source = (ROOT / 'devil_designer' / 'native.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
        for name in (
            'DD_OT_native_canvas', 'DD_PT_native_garment', 'DD_PT_native_library',
            'DD_PT_native_simulate', 'DD_TL_select', 'DD_TL_rectangle', 'DD_TL_sew',
            'DD_TL_grab', 'DD_MT_native_context',
        ):
            self.assertIn(name, classes)
        self.assertIn("WORKSPACE_NAME = 'Devil Designer'", source)
        self.assertIn('workspace.duplicate', source)
        self.assertIn('workspace_screen_ready', source)
        self.assertIn('VIEW3D_HT_header', source)
        self.assertIn('ops.gpencil.primitive_circle', source)
        self.assertIn("space_type='VIEW_3D'", source)
        self.assertIn('devil_designer.set_pattern_tool', source)
        self.assertNotIn('VIEW3D_HT_header.append', source)

    def test_classic_editor_keeps_native_toggle(self):
        source = (ROOT / 'devil_designer' / 'editor.py').read_text(encoding='utf-8')
        self.assertIn('native: bpy.props.BoolProperty', source)
        self.assertIn('scope_event', source)
        self.assertIn('context_click', source)

    def test_spec_records_dedicated_workspace_and_n_panel(self):
        spec = (ROOT / 'SPEC.md').read_text(encoding='utf-8')
        self.assertIn('N-panel', spec)
        self.assertIn('native header', spec)
        self.assertIn('Devil Designer workspace', spec)
        self.assertNotIn('do not add an N-panel', spec)

    def test_bl_info_matches_manifest_version(self):
        init_source = (ROOT / 'devil_designer' / '__init__.py').read_text(encoding='utf-8')
        manifest = (ROOT / 'devil_designer' / 'blender_manifest.toml').read_text(encoding='utf-8')
        self.assertIn('"version": (0, 15, 0)', init_source)
        self.assertIn('version = "0.15.0"', manifest)
