import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import importador


def response(start, stop, page):
    day = start if page == 1 else stop
    row = {"game": {"slug": "quiniela"}, "drawDate": str(day), "resultData": {"signos": ["X"]}}
    return {"success": True, "data": [row],
            "meta": {"page": page, "total": 2, "hasNext": page == 1}}


class Tests(unittest.TestCase):
    @patch("importador.fetch", side_effect=response)
    def test_calendar(self, fetch):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "output"
            importador.download(date(2026, 12, 17), out)
            files = sorted(out.glob("*.json"))
            self.assertEqual(len(files), 72)
            self.assertEqual(files[0].name, "2021-01-01_2021-01-31.json")
            self.assertEqual(files[-1].name, "2026-12-01_2026-12-17.json")
            self.assertTrue((out / "2024-02-01_2024-02-29.json").exists())
            self.assertEqual(sum(len(json.loads(f.read_text())["data"]) for f in files), 144)

    def test_incomplete(self):
        day = date(2021, 1, 1)
        data = response(day, day, 1)
        data["meta"]["hasNext"] = False
        with patch("importador.fetch", return_value=data), self.assertRaises(ValueError):
            importador.month(day, day)

    @patch("importador.fetch", side_effect=response)
    def test_duplicate(self, fetch):
        day = date(2021, 1, 1)
        with self.assertRaises(ValueError):
            importador.month(day, day)

    @patch.dict("os.environ", LOTERIAS_API_KEY="test-value")
    @patch("importador.urllib.request.build_opener")
    def test_echo(self, opener):
        opener.return_value.open.return_value.__enter__.return_value.read.return_value = b'{"echo":"test-value"}'
        with self.assertRaises(ValueError):
            importador.fetch(date.today(), date.today(), 1)
