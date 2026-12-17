import os
import tempfile
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

class UITests(unittest.TestCase):
    def test_dashboard_and_review_flow(self):
        with tempfile.TemporaryDirectory() as t:
            previous=os.environ.get("STUDIO_DB_PATH")
            os.environ["STUDIO_DB_PATH"]=str(Path(t)/"studio.sqlite")
            try:
                app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),default_timeout=20).run()
                self.assertEqual(len(app.exception),0)
                self.assertGreaterEqual(len(app.metric),4)
                app.sidebar.radio[0].set_value("Criar campanha").run()
                self.assertEqual(len(app.exception),0)
                app.button[0].click().run()
                self.assertEqual(len(app.exception),0)
                self.assertTrue(any("Rascunho salvo" in x.value for x in app.success))
                app.sidebar.radio[0].set_value("Revisão e exportação").run()
                self.assertEqual(len(app.exception),0)
                app.text_area[0].set_value("Revisão de teste: oferta e CTA conferidos.")
                app.checkbox[0].set_value(True)
                app.button[0].click().run()
                self.assertEqual(len(app.exception),0)
                self.assertTrue(any("Aprovado" in x.value for x in app.caption))
                app.sidebar.radio[0].set_value("Experimento A/B").run()
                self.assertEqual(len(app.exception),0)
                self.assertEqual(len(app.metric),3)
            finally:
                if previous is None:os.environ.pop("STUDIO_DB_PATH",None)
                else:os.environ["STUDIO_DB_PATH"]=previous
