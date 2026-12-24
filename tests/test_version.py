import ast
import tomllib
import unittest
from pathlib import Path


class VersionTests(unittest.TestCase):
    def test_legacy_bl_info_matches_the_extension_manifest(self):
        root = Path(__file__).resolve().parents[1]
        manifest = tomllib.loads((root / 'devil_designer' / 'blender_manifest.toml').read_text(encoding='utf-8'))
        module = ast.parse((root / 'devil_designer' / '__init__.py').read_text(encoding='utf-8'))
        assignment = next(node for node in module.body if isinstance(node, ast.Assign)
                          and any(isinstance(target, ast.Name) and target.id == 'bl_info' for target in node.targets))
        info = ast.literal_eval(assignment.value)
        version = '.'.join(str(part) for part in info['version'])
        self.assertEqual(version, manifest['version'])
        self.assertEqual(info['blender'], (5, 2, 0))
