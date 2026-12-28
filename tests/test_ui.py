"""Test ui checks."""

import unittest, tempfile
from pathlib import Path
from powerwise import storage


class Dashboard(unittest.TestCase):
    def test_approval(self):
        from streamlit.testing.v1 import AppTest

        previous = storage.DB
        self.addCleanup(setattr, storage, "DB", previous)
        with tempfile.TemporaryDirectory() as folder:
            storage.DB = Path(folder) / "ui.db"
            app = AppTest.from_file("../app.py", default_timeout=30).run()
            self.assertFalse(app.exception)
            next(b for b in app.button if b.label == "Generate schedule").click().run()
            self.assertFalse(app.exception)
            for widget in app.checkbox:
                widget.check()
            app.run()
            next(b for b in app.button if b.label.startswith("Approve")).click().run()
            self.assertFalse(app.exception)
            db = storage.connect()
            self.assertEqual(storage.state(db, "Home")[0], 1)
            db.close()
