import unittest
from pathlib import Path


class UserErrorTests(unittest.TestCase):
    def test_unexpected_errors_hide_raw_exception_text(self):
        root = Path(__file__).resolve().parents[1]
        operators = (root / 'devil_designer' / 'operators.py').read_text(encoding='utf-8')
        editor = (root / 'devil_designer' / 'editor.py').read_text(encoding='utf-8')
        draw = (root / 'devil_designer' / 'draw.py').read_text(encoding='utf-8')
        message = 'Something went wrong. Check the Blender console for details, then try again.'
        self.assertIn(message, operators)
        self.assertIn('UNEXPECTED_ERROR', editor)
        self.assertNotIn("Unexpected error: {label}", operators)
        self.assertNotIn("Unexpected error: {label}", editor)
        self.assertNotIn('f"Editor error: {exc}"', editor)
        self.assertNotIn('f"Render error: {exc}"', editor)
        self.assertNotIn('f"Render error: {exc}"', draw)
        self.assertIn('The editor hit a problem. Your design is saved in the scene. Try the last action again.', editor)
        self.assertIn('The editor could not draw. Close and reopen Devil Designer, then try again.', editor)
        self.assertIn('The editor could not draw. Close and reopen Devil Designer, then try again.', draw)
