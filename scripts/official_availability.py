"""Collect explicitly listed Out/Doubtful players from the official Bundesliga matchday preview.
No API key. Fail closed: no player status is invented from news headlines.
"""
import json, pathlib, re, urllib.request, datetime, html
from html.parser import HTMLParser
ROOT=pathlib.Path(__file__).resolve().parents[1]
URL="https://www.bundesliga.com/en/bundesliga/news/team-news-line-ups-2026-27-bayern-dortmund-fantasy-20707"
class Text(HTMLParser):
    def __init__(self): super().__init__();self.parts=[]
    def handle_data(self,data):
        if data.strip(): self.parts.append(html.unescape(data.strip()))
try:
    req=urllib.request.Request(URL,headers={"User-Agent":"Mozilla/5.0 (compatible; MatchPredictAI/1.9; public football preview)"})
    with urllib.request.urlopen(req,timeout=25) as response:
        body=response.read(1500000).decode("utf-8","replace")
    parser=Text();parser.feed(body)
    lines=parser.parts
    clubs=["Bayern","Dortmund","Leipzig","Leverkusen","Frankfurt","Bremen","Stuttgart","Freiburg","Hoffenheim","Augsburg","Mainz","Hamburg","St. Pauli","Cologne","Köln","Wolfsburg","Gladbach","Union","Heidenheim","Paderborn","Elversberg","Schalke"]
    data={}
    for i,line in enumerate(lines):
        match=re.match(r"^(.{3,60}):\\s*(.*)$",line)
        if not match or not any(c.lower() in match.group(1).lower() for c in clubs):continue
        club=match.group(1).strip()
        section=" ".join(lines[i+1:i+13])
        # Only take explicit source labels and stop before the next field/coach.
        out=re.search(r"\\bOut:\\s*(.+?)(?=\\s+(?:Doubtful:|Coach:|Suspended:|\\w.{0,30}:)|$)",section,re.I)
        doubtful=re.search(r"\\bDoubtful:\\s*(.+?)(?=\\s+(?:Coach:|Out:|Suspended:|\\w.{0,30}:)|$)",section,re.I)
        if not out and not doubtful:continue
        def players(value):
            if not value:return []
            return [x.strip() for x in re.split(r",\\s*",value) if 2<len(x.strip())<90][:15]
        data[club]={"out":players(out.group(1) if out else ""),"doubtful":players(doubtful.group(1) if doubtful else "")}
    if not data:raise RuntimeError("No explicitly labelled club availability sections found")
    output={"updatedAt":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source":"Bundesliga official matchday preview","sourceUrl":URL,"teams":data}
    (ROOT/"official-availability.json").write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\\n")
    print("Saved official availability for",len(data),"clubs")
except Exception as exc:
    print("Official preview not available or parsing failed; preserving existing feed:",exc)
