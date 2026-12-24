import unittest
from pathlib import Path


class DocumentRevisionTests(unittest.TestCase):
    def test_pending_and_nudge_checks_use_revision_instead_of_dumps(self):
        root = Path(__file__).resolve().parents[1]
        editor = (root / 'devil_designer' / 'editor.py').read_text(encoding='utf-8')
        tools = (root / 'devil_designer' / 'design_tools.py').read_text(encoding='utf-8')
        self.assertIn("burst['document'] != self.document_revision()", editor)
        self.assertIn("pending['source'] != self.document_revision()", editor)
        self.assertIn("document=self.document_revision()", editor)
        self.assertNotIn("burst['document'] != self.session.document.dumps()", editor)
        self.assertNotIn("pending['source'] != self.session.document.dumps()", editor)
        self.assertIn("pending['source']!=self.document_revision()", tools)
        self.assertIn("pre['source']!=self.document_revision()", tools)
        self.assertNotIn("pending['source']!=self.session.document.dumps()", tools)
        self.assertIn('self.bump_document_revision()', editor)
        self.assertIn('if self._stored != previous:', editor)
        self.assertIn('def document_revision(self):', tools)
        self.assertIn('def bump_document_revision(self):', tools)
