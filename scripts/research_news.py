"""Collect public football headlines without scraping article bodies.
Headlines are leads for manual verification, not confirmed injury/lineup facts.
"""
import json,urllib.request,urllib.parse,xml.etree.ElementTree as ET,datetime,pathlib,time,re,collections,email.utils,unicodedata
root=pathlib.Path(__file__).resolve().parents[1]
# 2026/27 first-division roster verified against the official club overview:
# https://www.bundesliga.com/en/bundesliga/clubs (2026-12-19).
# Keep the existing international selection and the same number of RSS requests.
clubs = {
    "Bayern München": ("Bayern", "Bayern Munich", "FC Bayern"),
    "Borussia Dortmund": ("Dortmund", "BVB"),
    "Bayer Leverkusen": ("Bayer 04 Leverkusen", "Leverkusen", "Bayer 04"),
    "RB Leipzig": ("RB Leipzig", "Rasenballsport Leipzig"),
    "VfB Stuttgart": ("VfB Stuttgart", "Stuttgart"),
    "Eintracht Frankfurt": ("Eintracht Frankfurt", "SGE", "Frankfurt"),
    "Borussia Mönchengladbach": ("Gladbach", "Mönchengladbach", "Moenchengladbach"),
    "SC Freiburg": ("Sport-Club Freiburg", "Freiburg"),
    "TSG Hoffenheim": ("Hoffenheim", "TSG 1899 Hoffenheim"),
    "Werder Bremen": ("Werder", "SV Werder Bremen"),
    "1. FC Union Berlin": ("Union Berlin", "1. FC Union", "Eisern Union"),
    "1. FSV Mainz 05": ("Mainz 05", "Mainz", "FSV Mainz"),
    "FC Augsburg": ("Augsburg", "FC Augsburg"),
    "Hamburger SV": ("HSV", "Hamburger SV"),
    "1. FC Köln": ("FC Köln", "FC Koeln", "Effzeh"),
    "SC Paderborn 07": ("Paderborn", "SC Paderborn"),
    "SV Elversberg": ("Elversberg", "SV Elversberg"),
    "FC Schalke 04": ("Schalke", "Schalke04", "FC Schalke"),
    "Arsenal": ("Arsenal", "FC Arsenal"),
    "Liverpool": ("Liverpool", "Liverpool FC", "FC Liverpool"),
    "Manchester City": ("Manchester City", "Man City"),
    "Real Madrid": ("Real Madrid",),
    "FC Barcelona": ("FC Barcelona", "Barça", "Barca"),
    "Inter Mailand": ("Inter Mailand", "Inter Milan", "Internazionale"),
    "Juventus": ("Juventus", "Juve"),
    "Paris Saint-Germain": ("Paris Saint-Germain", "PSG", "Paris SG"),
}
teams = tuple(clubs)


def headline_text(title, publisher):
    """Exclude the RSS publisher suffix before testing team relevance."""
    head, sep, suffix = title.rpartition(" - ")
    if sep and suffix.strip().casefold() == publisher.strip().casefold():
        return head
    return title


def token_text(text):
    # Compare complete words, not substrings or accents. For example, a title
    # about Schalke must not be assigned to Gladbach just because RSS returned it.
    plain = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return " " + " ".join(re.findall(r"[a-z0-9]+", plain)) + " "


def relevant_headline(team, title, publisher):
    title_tokens = token_text(headline_text(title, publisher))
    return any(token_text(alias) in title_tokens for alias in (team, *clubs[team]))

result={}
now=datetime.datetime.now(datetime.timezone.utc)
for team in teams:
    query=urllib.parse.quote(team+' Fußball Verletzung Sperre Ausfall Aufstellung')
    url='https://news.google.com/rss/search?q='+query+'&hl=de&gl=DE&ceid=DE:de'
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"MatchPredictAI/0.7 (public RSS headlines)"})
        with urllib.request.urlopen(req,timeout=12) as res: data=res.read(350000)
        xml=ET.fromstring(data)
        channel=xml.find('channel') if xml.tag=='rss' else None
        if channel is None:
            raise ValueError('Missing RSS channel')
        items=[]
        for item in channel.findall('item')[:15]:
            title=item.findtext('title','').strip()
            link=item.findtext('link','').strip()
            date=item.findtext('pubDate','').strip()
            if title and link.startswith('https://'):
                try:
                    published=email.utils.parsedate_to_datetime(date)
                    if published.tzinfo is None: published=published.replace(tzinfo=datetime.timezone.utc)
                    if published>now+datetime.timedelta(hours=1) or now-published>datetime.timedelta(days=7): continue
                except (TypeError,ValueError,OverflowError): continue
                publisher=item.findtext('source','').strip() or (title.rsplit(' - ',1)[-1] if ' - ' in title else '')
                # Search results are only candidates; never assign an unrelated
                # or publisher-only club mention as a news item for this club.
                if not relevant_headline(team, title, publisher): continue
                items.append({"title":title,"url":link,"published":date,"publisher":publisher})
        result[team]=items
    except Exception as e:
        print('RSS unavailable for',team,type(e).__name__)
    time.sleep(.15)
# Multi-source headline agreement is only a research lead, never a verified absence.
pattern=re.compile(r"\b([A-ZÄÖÜ][a-zäöüßéèáíóú-]+(?:\s+[A-ZÄÖÜ][a-zäöüßéèáíóú-]+){1,2})\s+(?:fällt\s+aus|fehlt\s+(?:gegen|am|beim)|ist\s+gesperrt|muss\s+pausieren)\b",re.I)
candidates={}
for team,articles in result.items():
    by_name=collections.defaultdict(list)
    for article in articles:
        title=headline_text(article["title"],article["publisher"])
        if re.search(r"\b(nicht|kein|fraglich|könnte|droht|wohl|angeblich)\b",title,re.I): continue
        for match in pattern.finditer(title):
            name=match.group(1).strip()
            if name.casefold() in {"bayern münchen","werder bremen","borussia dortmund","real madrid"}: continue
            by_name[name.casefold()].append((name,article))
    candidates[team]=[]
    for records in by_name.values():
        publishers={a["publisher"].casefold() for _,a in records if a["publisher"]}
        if len(publishers)>=2:
            candidates[team].append({"player":records[0][0],"status":"Mehrere Schlagzeilen – nicht verifiziert","sources":[a for _,a in records[:4]],"independentPublishers":len(publishers)})
if result:
    (root/'football-news.json').write_text(json.dumps({"updatedAt":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source":"Google News RSS headlines","teams":result,"candidates":candidates},ensure_ascii=False,indent=2)+'\n')
    print('Saved headlines for',len(result),'teams')
else: print('No feeds reachable; existing data preserved')
