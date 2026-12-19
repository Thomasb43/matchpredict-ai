"""Offline regression fixtures: fictional players and the observed field layout."""
import json
import pathlib
import tempfile
import unittest

from scripts import official_availability as official


def section(club, out="Testspieler (foot)", doubtful="–", *, coach=True, before=""):
    fields = f"<strong>{club}:</strong> A - B<br>{before}"
    if out is not None:
        fields += f"<strong>Out:</strong> {out}<br>"
    if doubtful is not None:
        fields += f"Doubtful: {doubtful}<br>"
    if coach:
        fields += "<strong>Coach:</strong> Testcoach"
    return f"<p>{fields}</p>"


def matchday():
    clubs = (
        "Bayern", "Bremen", "Leverkusen", "Frankfurt", "Augsburg", "Paderborn",
        "Mainz", "Cologne", "Elversberg", "Hamburg", "Leipzig", "Dortmund",
        "Freiburg", "Stuttgart", "Union", "Hoffenheim", "Schalke", "Gladbach",
    )
    return "<p>" + "".join(section(club) for club in clubs) + "</p>"


class PreviewTests(unittest.TestCase):
    def test_final_multiword_name_and_final_doubtful(self):
        actual = official.parse_preview(section("Cologne",
            "Beispiel (ankle), Van den Muster (muscular)", "Letzter Spieler (foot)"))
        self.assertEqual(actual["Cologne"], {
            "out": ["Beispiel (ankle)", "Van den Muster (muscular)"],
            "doubtful": ["Letzter Spieler (foot)"],
        })

    def test_all_18_clubs_and_nested_paragraphs(self):
        result = official.parse_preview(matchday())
        self.assertEqual(len(result), 18)
        self.assertTrue(all(x["out"] == ["Testspieler (foot)"] for x in result.values()))

    def test_explicit_none(self):
        self.assertEqual(official.parse_preview(section("Bayern", "-", "—"))["Bayern"],
                         {"out": [], "doubtful": []})

    def test_completed_match_without_doubtful(self):
        result = official.parse_preview(section("Bremen", doubtful=None,
            before="<strong>Unused subs:</strong> Testreserve<br>"))
        self.assertEqual(result["Bremen"], {"out": ["Testspieler (foot)"], "doubtful": []})

    def test_incomplete_cannot_steal_next_club_fields(self):
        for bad in (section("Dortmund", out=None), section("Dortmund", coach=False)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                official.parse_preview(bad + section("Leipzig"))

    def test_match_headings_and_scripts_not_club_rows(self):
        result = official.parse_preview(
            "<p>Bayern vs. Bremen: Preview</p><script>Out: Fake (ankle)</script>"
            "<p>Other: <br>Out: Fake (foot)<br>Coach: Test</p>" + section("Bayern"))
        self.assertEqual(set(result), {"Bayern"})

    def test_inline_markup_unicode_and_reason_comma(self):
        result = official.parse_preview(section("Köln",
            "Léon&nbsp;van <em>der</em> M<strong>uster</strong> (illness, recovery)"))
        self.assertEqual(result["Cologne"]["out"], ["Léon van der Muster (illness, recovery)"])

    def test_malformed_player_rejected(self):
        for bad in ("", "Van den Muster", "Testspieler (foot),", "A (foot) Other: Value"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                official.parse_preview(section("Bayern", bad))

    def test_identical_duplicate_and_conflicting_duplicate(self):
        self.assertEqual(len(official.parse_preview(section("Bayern") * 2)), 1)
        with self.assertRaises(ValueError):
            official.parse_preview(section("Bayern") + section("Bayern", "Other (knee)"))

    def test_duplicate_field_rejected(self):
        with self.assertRaises(ValueError):
            official.parse_preview(section("Bayern", before="Out: Andere (foot)<br>"))

    def test_no_valid_sections(self):
        with self.assertRaises(ValueError):
            official.parse_preview("<p>No team information available</p>")

    def test_refresh_preserves_previous_feed_on_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder) / "feed.json"
            target.write_bytes(b'{"previous":true}\n')
            def unavailable():
                raise OSError("network")
            for fetch in (lambda: section("Bayern"), lambda: "<p>Empty</p>", unavailable,
                          lambda: matchday().replace("Testspieler (foot)", "truncated")):
                with self.subTest(fetch=fetch):
                    self.assertFalse(official.refresh(target, fetch))
                    self.assertEqual(target.read_bytes(), b'{"previous":true}\n')
                    self.assertEqual(list(target.parent.iterdir()), [target])

    def test_source_metadata_from_visible_article_date(self):
        html = ("<title>Bundesliga Matchday 14 probable teams | Bundesliga</title>"
                "<h1>Bundesliga Matchday <em>14</em> probable teams</h1>"
                "<div><span>18.12.2026</span><span>4 min read</span></div>"
                "<h2>Saturday, 19 December</h2>" + matchday())
        self.assertEqual(official.preview_metadata(html),
                         {"matchday": 14, "sourceDate": "2026-12-18", "sourceDateKind": "article"})

    def test_explicit_update_preferred_over_display_and_publication(self):
        html = ('<meta property="article:published_time" content="2026-12-15T12:04:00Z">'
                '<meta property="article:modified_time" content="2026-12-18T23:30:00+01:00">'
                '<h1>Bundesliga Matchday 14 probable teams</h1>17.12.2026 3 min read')
        self.assertEqual(official.preview_metadata(html),
                         {"matchday": 14, "sourceDate": "2026-12-18", "sourceDateKind": "modified"})

    def test_publication_date_explicitly_labelled(self):
        html = ('<meta property="article:published_time" content="2026-12-15">'
                '<title>Bundesliga Matchday 14 probable teams</title>')
        self.assertEqual(official.preview_metadata(html),
                         {"matchday": 14, "sourceDate": "2026-12-15", "sourceDateKind": "published"})

    def test_unknown_date_is_not_inferred_from_fixtures_or_fetch(self):
        html = ('<h1>Bundesliga Matchday 14 probable teams</h1>'
                '<h2>Saturday</h2>19.12.2026 4 min read' + matchday())
        self.assertEqual(official.preview_metadata(html), {"matchday": 14})

    def test_invalid_future_conflicting_and_unrelated_metadata(self):
        h = '<h1>Bundesliga Matchday 14 probable teams</h1>'
        for suffix in ("31.02.2026 4 min read", "01.01.2099 4 min read"):
            self.assertEqual(official.preview_metadata(h + suffix), {"matchday": 14})
        self.assertEqual(official.preview_metadata(
            '<meta property="article:modified_time" content="2026-12-18">'
            '<meta property="article:modified_time" content="2026-12-17">' + h), {"matchday": 14})
        self.assertEqual(official.preview_metadata(
            '<title>Bundesliga Matchday 13 probable teams</title>' + h), {})
        self.assertEqual(official.preview_metadata(
            '<meta property="article:modified_time" content="2026-12-18"><h1>Other article</h1>'), {})

    def test_refresh_writes_source_date_separately_and_keeps_all_teams(self):
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder) / "feed.json"
            html = '<h1>Bundesliga Matchday 14 probable teams</h1>10.12.2026 4 min read' + matchday()
            self.assertTrue(official.refresh(target, lambda: html))
            result = json.loads(target.read_text())
            self.assertEqual(result["sourceDate"], "2026-12-10")
            self.assertEqual(result["matchday"], 14)
            self.assertNotEqual(result["updatedAt"][:10], result["sourceDate"])
            self.assertEqual(len(result["teams"]), 18)

    def test_complete_matchday_refresh_preserves_schema(self):
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder) / "feed.json"
            self.assertTrue(official.refresh(target, matchday))
            result = json.loads(target.read_text())
            self.assertEqual(set(result), {"source", "updatedAt", "sourceUrl", "teams"})
            self.assertEqual(result["sourceUrl"], official.URL)
            self.assertEqual(len(result["teams"]), 18)
            self.assertEqual(list(target.parent.iterdir()), [target])


if __name__ == "__main__":
    unittest.main()
