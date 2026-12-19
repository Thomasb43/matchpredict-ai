"""Read explicit Out/Doubtful lists in the official Bundesliga matchday preview.

No API key or inferred player status. A malformed/incomplete preview must not
replace the last successful feed.
"""
import datetime
import json
import pathlib
import re
import tempfile
import urllib.request
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1]
URL = "https://www.bundesliga.com/en/bundesliga/news/team-news-line-ups-2026-27-bayern-dortmund-fantasy-20707"
MAX_BYTES = 4_000_000
EXPECTED_CLUBS = 18
CLUBS = (
    "Bayern", "Dortmund", "Leipzig", "Leverkusen", "Frankfurt", "Bremen",
    "Stuttgart", "Freiburg", "Hoffenheim", "Augsburg", "Mainz", "Hamburg",
    "St. Pauli", "Cologne", "Köln", "Wolfsburg", "Gladbach", "Union",
    "Heidenheim", "Paderborn", "Elversberg", "Schalke",
)
CLUB_NAMES = {name.casefold(): name for name in CLUBS}
CLUB_NAMES["köln"] = "Cologne"
FIELD = re.compile(r"^(Out|Doubtful|Coach):\s*(.*)$", re.I)
ENTRY = re.compile(r"([^(),:]+?)\s*\(([^()]+)\)")


class Paragraphs(HTMLParser):
    """Keep actual paragraph/line boundaries, not arbitrary inline text nodes."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paragraphs = []
        self.lines = []
        self.parts = []
        self.in_paragraph = False
        self.hidden = 0

    def flush_line(self):
        line = " ".join("".join(self.parts).split())
        if line:
            self.lines.append(line)
        self.parts = []

    def flush_paragraph(self):
        self.flush_line()
        if self.lines:
            self.paragraphs.append(self.lines)
        self.lines = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        if self.hidden:
            return
        if tag == "p":
            self.flush_paragraph()
            self.in_paragraph = True
        elif tag == "br" and self.in_paragraph:
            self.flush_line()

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
            return
        if not self.hidden and tag == "p":
            self.flush_paragraph()
            self.in_paragraph = False

    def handle_data(self, data):
        if self.in_paragraph and not self.hidden:
            self.parts.append(data)


def players(value):
    """Preserve complete names/reasons; split only on commas between entries."""
    if value in {"-", "–", "—"}:
        return []
    entries = []
    pos = 0
    while pos < len(value):
        match = ENTRY.match(value, pos)
        if not match:
            raise ValueError("Malformed player entry")
        name, reason = (" ".join(part.split()) for part in match.groups())
        if not name or not any(c.isalpha() for c in name) or not reason:
            raise ValueError("Empty name or reason")
        entries.append(f"{name} ({reason})")
        pos = match.end()
        if pos == len(value):
            break
        separator = re.match(r"\s*,\s*", value[pos:])
        if not separator or pos + separator.end() == len(value):
            raise ValueError("Malformed player separator")
        pos += separator.end()
    if not entries:
        raise ValueError("Missing availability value")
    return entries


def parse_preview(body):
    parser = Paragraphs()
    parser.feed(body)
    parser.close()
    parser.flush_paragraph()
    data = {}
    for lines in parser.paragraphs:
        header, _, _ = lines[0].partition(":")
        club = CLUB_NAMES.get(header.strip().casefold())
        if not club or ":" not in lines[0]:
            continue
        fields = {}
        for line in lines[1:]:
            match = FIELD.fullmatch(line)
            if not match:
                continue
            key, value = match.group(1).lower(), match.group(2).strip()
            if key in fields:
                raise ValueError(f"{club}: duplicate {key} field")
            fields[key] = value
            if key == "coach":
                break
        # The completed-match layout can omit Doubtful, but still includes
        # Out and Coach. A missing Out must never mean 'no players out'.
        if "out" not in fields or not fields.get("coach"):
            raise ValueError(f"{club}: incomplete preview section")
        entry = {
            "out": players(fields["out"]),
            "doubtful": players(fields["doubtful"]) if "doubtful" in fields else [],
        }
        if club in data and data[club] != entry:
            raise ValueError(f"{club}: conflicting preview sections")
        data[club] = entry
    if not data:
        raise ValueError("No explicitly labelled club availability sections found")
    return data



# Only explicit dates associated with the article are eligible. Never use the
# HTTP fetch time or the dates of the individual fixtures as the article date.
class PreviewMetadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.heading = None
        self.title = None
        self.capture = None
        self.parts = []
        self.after_heading = None
        self.meta = {"article:modified_time": [], "article:published_time": []}
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        if self.hidden:
            return
        if tag in {"h1", "title"}:
            self.capture = tag
            self.parts = []
        elif tag == "meta":
            a = dict(attrs)
            key = (a.get("property") or "").lower()
            if key in self.meta:
                self.meta[key].append(a.get("content") or "")
        elif tag in {"h2", "h3"} and self.after_heading is not None:
            # Stop before the fixture/summary headings.
            if len(self.after_heading) < 256:
                self.after_heading += " " * (256 - len(self.after_heading))

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
            return
        if not self.hidden and self.capture == tag:
            value = " ".join("".join(self.parts).split())
            if tag == "h1" and self.heading is None:
                self.heading = value
                self.after_heading = ""
            elif tag == "title":
                self.title = value
            self.capture = None

    def handle_data(self, data):
        if self.hidden:
            return
        if self.capture:
            self.parts.append(data)
        elif self.after_heading is not None and len(self.after_heading) < 256:
            self.after_heading += data[:256 - len(self.after_heading)] + " "


def valid_source_date(value):
    """Return a real calendar date or None, tolerating the source's local day."""
    try:
        # Metadata may contain a date or ISO-8601 datetime, not relative times.
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            date = datetime.date.fromisoformat(value)
        else:
            stamp = datetime.datetime.fromisoformat(value)
            if stamp.tzinfo is None:
                return None
            date = stamp.date()
        if date > datetime.datetime.now(datetime.timezone.utc).date() + datetime.timedelta(days=1):
            return None
        return date.isoformat()
    except (TypeError, ValueError):
        return None


def preview_metadata(body):
    parser = PreviewMetadata()
    parser.feed(body)
    parser.close()
    result = {}
    pattern = r"\bBundesliga Matchday ([1-9]|[12][0-9]|3[0-4]) probable teams\b"
    days = {int(m.group(1)) for value in (parser.heading, parser.title)
            if value and (m := re.search(pattern, value, re.I))}
    if len(days) != 1:
        return result
    result["matchday"] = days.pop()
    # Modified time is explicit when present. If not, the visible article date
    # (as shown next to the read time) is preferred over publication metadata.
    visible = re.match(r"^\s*(\d{2})\.(\d{2})\.(\d{4})\s+\d+\s+min read\b",
                       parser.after_heading or "", re.I)
    visible_value = (f"{visible[3]}-{visible[2]}-{visible[1]}" if visible else "")
    candidates = [
        ("modified", parser.meta["article:modified_time"]),
        ("article", [visible_value] if visible else []),
        ("published", parser.meta["article:published_time"]),
    ]
    for kind, values in candidates:
        dates = {valid_source_date(value) for value in values}
        if len(dates) == 1 and None not in dates:
            result.update(sourceDate=dates.pop(), sourceDateKind=kind)
            break
    return result


def fetch_preview():
    req = urllib.request.Request(
        URL, headers={"User-Agent": "Mozilla/5.0 (compatible; MatchPredictAI/1.9; public football preview)"}
    )
    with urllib.request.urlopen(req, timeout=25) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("Preview exceeds size limit")
    return body.decode("utf-8")


def refresh(target=ROOT / "official-availability.json", fetch=fetch_preview):
    try:
        body = fetch()
        data = parse_preview(body)
        if len(data) != EXPECTED_CLUBS:
            raise ValueError(f"Incomplete matchday: {len(data)}/{EXPECTED_CLUBS} clubs")
        output = {
            "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "source": "Bundesliga official matchday preview",
            "sourceUrl": URL,
            "teams": data,
            **preview_metadata(body),
        }
        # Write beside the old file, replace only after a complete valid write.
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=target.parent, delete=False
        ) as temp:
            temporary = pathlib.Path(temp.name)
        try:
            temporary.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        print("Saved official availability for", len(data), "clubs")
        return True
    except Exception as exc:
        print("Official preview not available or parsing failed; preserving existing feed:", exc)
        return False


if __name__ == "__main__":
    refresh()
