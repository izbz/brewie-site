"""Run with:  .venv/bin/python -m unittest tests"""

import re
import tempfile
import unittest
from pathlib import Path

from app import create_app, get_db


class SiteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "leads.sqlite3")
        self.app = create_app({"TESTING": True, "LEADS_DB": self.db_path, "SECRET_KEY": "test"})
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def csrf(self):
        page = self.client.get("/early-access?from=hero").get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)

    def leads(self):
        with self.app.app_context():
            return get_db().execute("SELECT * FROM leads").fetchall()

    def valid_form(self, **overrides):
        form = {
            "csrf_token": self.csrf(),
            "source": "hero",
            "name": "Sam Rivera",
            "email": "Sam@GoldenHour.example",
            "brewery": "Golden Hour Brewing",
            "role": "brewer",
            "fermenters": "4-8",
            "packaging": ["kegs", "cans", "not-a-format"],
            "current_tool": "spreadsheets",
            "message": "We can monthly.",
        }
        form.update(overrides)
        return form

    def test_pages_render(self):
        for path in ["/", "/features", "/early-access", "/early-access/thanks", "/robots.txt", "/sitemap.xml"]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/missing").status_code, 404)

    def test_every_cta_points_at_the_form(self):
        for path in ["/", "/features"]:
            page = self.client.get(path).get_data(as_text=True)
            self.assertIn('href="/early-access?from=', page)

    def test_valid_request_is_saved(self):
        response = self.client.post("/early-access", data=self.valid_form())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/early-access/thanks"))

        [lead] = self.leads()
        self.assertEqual(lead["email"], "sam@goldenhour.example")
        self.assertEqual(lead["brewery"], "Golden Hour Brewing")
        self.assertEqual(lead["packaging"], "kegs,cans")
        self.assertEqual(lead["source"], "hero")

        thanks = self.client.get("/early-access/thanks").get_data(as_text=True)
        self.assertIn("Thanks, Sam.", thanks)

    def test_missing_fields_are_reported_and_kept(self):
        response = self.client.post("/early-access", data=self.valid_form(email="not-an-email", brewery=" "))
        self.assertEqual(response.status_code, 422)
        page = response.get_data(as_text=True)
        self.assertIn("doesn&#39;t look like an email", page)
        self.assertIn("What&#39;s the brewery called?", page)
        self.assertIn('value="Sam Rivera"', page)
        self.assertEqual(self.leads(), [])

    def test_rejects_missing_csrf_token(self):
        response = self.client.post("/early-access", data=self.valid_form(csrf_token="wrong"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.leads(), [])

    def test_honeypot_is_dropped_quietly(self):
        response = self.client.post("/early-access", data=self.valid_form(company_website="spam.example"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.leads(), [])

    def test_export_leads(self):
        self.client.post("/early-access", data=self.valid_form())
        out = Path(self.tmp.name) / "leads.csv"
        result = self.app.test_cli_runner().invoke(args=["export-leads", "--out", str(out)])
        self.assertEqual(result.exit_code, 0, result.output)
        rows = out.read_text().splitlines()
        self.assertEqual(len(rows), 2)
        self.assertIn("Golden Hour Brewing", rows[1])


if __name__ == "__main__":
    unittest.main()
