"""Offline regression fixtures for the existing public RSS collector."""
import datetime
import email.utils
import io
import json
import pathlib
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from xml.sax.saxutils import escape

from scripts import official_availability

ROOT = pathlib.Path(__file__).resolve().parents[1]
# Bundesliga's published 2026/27 roster (19 December 2026).
BUNDESLIGA = {
    "Bayern München", "Borussia Dortmund", "Bayer Leverkusen", "RB Leipzig",
    "VfB Stuttgart", "Eintracht Frankfurt", "Borussia Mönchengladbach",
    "SC Freiburg", "TSG Hoffenheim", "Werder Bremen", "1. FC Union Berlin",
    "1. FSV Mainz 05", "FC Augsburg", "Hamburger SV", "1. FC Köln",
    "SC Paderborn 07", "SV Elversberg", "FC Schalke 04",
}
INTERNATIONAL = {"Arsenal", "Liverpool", "Manchester City", "Real Madrid",
                 "FC Barcelona", "Inter Mailand", "Juventus", "Paris Saint-Germain"}


def rss(articles=()):
    stamp = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))
    entries = []
    for i, (title, publisher) in enumerate(articles):
        entries.append(f"<item><title>{escape(title)}</title>"
                       f"<link>https://news.google.com/rss/articles/test{i}</link>"
                       f"<pubDate>{stamp}</pubDate><source>{escape(publisher)}</source></item>")
    return ("<rss><channel>" + "".join(entries) + "</channel></rss>").encode()


class CollectorTests(unittest.TestCase):
    def collect(self, responses=None, previous=None):
        calls = []
        responses = responses or {}
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            script = root / "scripts" / "research_news.py"
            script.parent.mkdir()
            shutil.copyfile(ROOT / "scripts" / "research_news.py", script)
            feed = root / "football-news.json"
            if previous is not None:
                feed.write_text(json.dumps(previous))

            def read(req, **kwargs):
                url = urlsplit(req.full_url)
                self.assertEqual((url.scheme, url.netloc, url.path),
                                 ("https", "news.google.com", "/rss/search"))
                team = parse_qs(url.query)["q"][0].split(" Fußball")[0]
                calls.append(team)
                value = responses.get(team, rss())
                if isinstance(value, Exception):
                    raise value
                return io.BytesIO(value)

            with patch("urllib.request.urlopen", read), patch("time.sleep"):
                runpy.run_path(str(script), run_name="__main__")
            return calls, json.loads(feed.read_text())

    def test_exact_current_18_clubs_and_existing_international_teams(self):
        calls, data = self.collect()
        self.assertEqual(set(calls), BUNDESLIGA | INTERNATIONAL)
        self.assertEqual(len(calls), 26)
        self.assertEqual(set(data["teams"]), BUNDESLIGA | INTERNATIONAL)

    def test_unrelated_headline_and_publisher_only_are_not_assigned(self):
        sample = rss([
            ("Schalke Verletzte: alle Ausfälle aktuell - Beispiel", "Beispiel"),
            ("HSV-Splitter – der Liveticker rund um die Rothosen - Beispiel", "Beispiel"),
            ("Gladbach: Testspieler fällt aus - Beispiel", "Beispiel"),
            ("Teamfremde Meldung - Gladbach Portal", "Gladbach Portal"),
            ("Mönchengladbach: Testspieler fraglich - Beispiel", "Beispiel"),
        ])
        _, data = self.collect({"Borussia Mönchengladbach": sample})
        titles = [a["title"] for a in data["teams"]["Borussia Mönchengladbach"]]
        self.assertEqual(len(titles), 2)
        self.assertTrue(all(t.startswith(("Gladbach:", "Mönchengladbach:")) for t in titles))

    def test_current_new_club_and_short_forms_keep_explicitly_relevant_links(self):
        _, data = self.collect({
            "FC Schalke 04": rss([("Schalke: Verletzte - Quelle", "Quelle"),
                                   ("Schalke04: Sperren - Quelle", "Quelle")]),
            "SV Elversberg": rss([("Elversberg: Kader - Quelle", "Quelle")]),
            "SC Paderborn 07": rss([("Paderborn: Kader - Quelle", "Quelle")]),
            "Hamburger SV": rss([("HSV-Splitter - Quelle", "Quelle"),
                                 ("HSVler ohne Teamzuordnung - Quelle", "Quelle")]),
        })
        self.assertEqual(len(data["teams"]["FC Schalke 04"]), 2)
        self.assertEqual(len(data["teams"]["SV Elversberg"]), 1)
        self.assertEqual(len(data["teams"]["SC Paderborn 07"]), 1)
        self.assertEqual(len(data["teams"]["Hamburger SV"]), 1)

    def test_failure_is_not_an_empty_success(self):
        _, data = self.collect({"Arsenal": OSError("test failed")})
        self.assertNotIn("Arsenal", data["teams"])
        self.assertEqual(data["teams"]["Liverpool"], [])

    def test_non_rss_response_is_not_a_completed_empty_search(self):
        _, data = self.collect({"Arsenal": b"<html>not an RSS feed</html>",
                                "Liverpool": b"<rss><not-channel/></rss>"})
        self.assertNotIn("Arsenal", data["teams"])
        self.assertNotIn("Liverpool", data["teams"])
        self.assertEqual(data["teams"]["Manchester City"], [])

    def test_all_failed_preserves_previous_feed(self):
        previous = {"sentinel": True}
        _, data = self.collect({team: OSError("unavailable")
                                for team in BUNDESLIGA | INTERNATIONAL}, previous)
        self.assertEqual(data, previous)


if __name__ == "__main__":
    unittest.main()
