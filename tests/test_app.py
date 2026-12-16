import csv
import io
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import app


class AppApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "kontakty.db"
        self.db_patch = patch.object(app, "DB", self.db_path)
        self.db_patch.start()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.server_thread = threading.Thread(target=self.server.serve_forever)
        self.server_thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join()
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def request(self, method, path, payload=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if payload is not None else {}
        request = Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            response = urlopen(request)
        except HTTPError as error:
            response = error
        body = response.read()
        content_type = response.headers.get("Content-Type", "")
        if "application/json" in content_type:
            body = json.loads(body.decode("utf-8"))
        return response.status, body

    def create_person(self, **overrides):
        person = {
            "full_name": "Anna Nowak",
            "lunch_dec_26": "Tak",
            "accept_max": "3",
        }
        person.update(overrides)
        return self.request("POST", "/api/people", person)

    def test_create_validates_required_fields_and_prevents_duplicates(self):
        status, body = self.request(
            "POST", "/api/people", {"full_name": " ", "lunch_dec_26": "Tak"}
        )
        self.assertEqual(status, 400)
        self.assertIn("wymagane", body["error"])

        status, body = self.create_person(lunch_dec_26="Maybe")
        self.assertEqual(status, 400)
        self.assertIn("Wybierz Tak lub Nie", body["error"])

        status, body = self.create_person(full_name="  Anna Nowak  ")
        self.assertEqual(status, 201)
        self.assertGreater(body["id"], 0)

        status, body = self.create_person(full_name="anna nowak")
        self.assertEqual(status, 409)
        self.assertIn("już istnieje", body["error"])

        status, stats = self.request("GET", "/api/stats")
        self.assertEqual(status, 200)
        self.assertEqual(stats, {"people": 1, "accept_max": 3, "volunteer_people": 3})

    def test_update_preserves_call_notes_when_ordinary_form_omits_them(self):
        status, created = self.create_person()
        self.assertEqual(status, 201)
        person_id = created["id"]

        status, body = self.request(
            "PUT",
            f"/api/people/{person_id}",
            {
                "full_name": "Anna Nowak",
                "lunch_dec_26": "Tak",
                "call_notes": "Preferuje kontakt po południu.",
            },
        )
        self.assertEqual(status, 200)

        status, body = self.request(
            "PUT",
            f"/api/people/{person_id}",
            {"full_name": "Anna Nowak", "lunch_dec_26": "Tak"},
        )
        self.assertEqual(status, 200)

        status, people = self.request("GET", "/api/people")
        self.assertEqual(status, 200)
        self.assertEqual(people[0]["call_notes"], "Preferuje kontakt po południu.")

    def test_list_filters_by_search_gender_and_volunteer_availability(self):
        self.create_person(full_name="Anna Nowak", gender="Kobiety")
        self.create_person(
            full_name="Jan Kowalski",
            gender="Mężczyźni",
            lunch_dec_26="Nie",
        )

        status, people = self.request(
            "GET", "/api/people?q=Anna&gender=Kobiety&volunteers=Tak"
        )
        self.assertEqual(status, 200)
        self.assertEqual([person["full_name"] for person in people], ["Anna Nowak"])

        status, people = self.request("GET", "/api/people?volunteers=Nie")
        self.assertEqual(status, 200)
        self.assertEqual([person["full_name"] for person in people], ["Jan Kowalski"])

    def test_checked_status_and_delete_report_missing_records(self):
        status, created = self.create_person()
        self.assertEqual(status, 201)
        person_id = created["id"]

        status, body = self.request(
            "PATCH", f"/api/people/{person_id}/checked", {"checked": "true"}
        )
        self.assertEqual(status, 400)

        status, body = self.request(
            "PATCH", f"/api/people/{person_id}/checked", {"checked": True}
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])

        status, people = self.request("GET", "/api/people")
        self.assertTrue(people[0]["checked"])

        status, body = self.request("DELETE", f"/api/people/{person_id}")
        self.assertEqual(status, 200)
        status, body = self.request("DELETE", f"/api/people/{person_id}")
        self.assertEqual(status, 404)

    def test_csv_export_uses_semicolon_and_includes_records(self):
        self.create_person(full_name="Łukasz Nowak")

        status, body = self.request("GET", "/export.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(body.decode("utf-8")), delimiter=";"))
        self.assertEqual(rows[1][0], "Łukasz Nowak")
        self.assertEqual(rows[0][0], "Imię i nazwisko")

    def test_connect_migrates_legacy_person_fields_without_losing_data(self):
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """CREATE TABLE people (
                    id INTEGER PRIMARY KEY,
                    first_name TEXT,
                    last_name TEXT,
                    street TEXT,
                    house_no TEXT,
                    lunch_dec_26 TEXT,
                    lunch_jan_1 TEXT,
                    lunch_jan_1_count TEXT
                )"""
            )
            connection.execute(
                """INSERT INTO people VALUES
                    (1, 'Anna', 'Nowak', 'Długa', '5', 'Tak', 'Tak', '4')"""
            )

        connection = app.connect()
        try:
            person = connection.execute(
                "SELECT full_name,address,lunch_jan_1 FROM people WHERE id=1"
            ).fetchone()
        finally:
            connection.close()

        self.assertEqual(tuple(person), ("Anna Nowak", "Długa 5", "4"))


if __name__ == "__main__":
    unittest.main()
