"""Collect public football headlines without scraping article bodies.
Headlines are leads for manual verification, not confirmed injury/lineup facts.
"""
import json,urllib.request,urllib.parse,xml.etree.ElementTree as ET,datetime,pathlib,time,re,collections,email.utils
root=pathlib.Path(__file__).resolve().parents[1]
teams=["Bayern München","Borussia Dortmund","Bayer Leverkusen","RB Leipzig","VfB Stuttgart","Eintracht Frankfurt","Borussia Mönchengladbach","VfL Wolfsburg","SC Freiburg","TSG Hoffenheim","Werder Bremen","1. FC Union Berlin","1. FSV Mainz 05","FC Augsburg","1. FC Heidenheim","FC St. Pauli","Hamburger SV","1. FC Köln","Arsenal","Liverpool","Manchester City","Real Madrid","FC Barcelona","Inter Mailand","Juventus","Paris Saint-Germain"]
result={}
now=datetime.datetime.now(datetime.timezone.utc)
for team in teams:
    query=urllib.parse.quote(team+' Fußball Verletzung Sperre Ausfall Aufstellung')
    url='https://news.google.com/rss/search?q='+query+'&hl=de&gl=DE&ceid=DE:de'
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"MatchPredictAI/0.7 (public RSS headlines)"})
        with urllib.request.urlopen(req,timeout=12) as res: data=res.read(350000)
        xml=ET.fromstring(data)
        items=[]
        for item in xml.findall('.//channel/item')[:8]:
            title=item.findtext('title','').strip()
            link=item.findtext('link','').strip()
            date=item.findtext('pubDate','').strip()
            if title and link.startswith('https://'):
                try:
                    published=email.utils.parsedate_to_datetime(date)
                    if published.tzinfo is None: published=published.replace(tzinfo=datetime.timezone.utc)
                    if published>now+datetime.timedelta(hours=1) or now-published>datetime.timedelta(days=7): continue
                except (TypeError,ValueError,OverflowError): continue
                publisher=item.findtext('source','').strip() or title.rsplit(' - ',1)[-1]
                items.append({"title":title,"url":link,"published":date,"publisher":publisher})
        result[team]=items
    except Exception as e:
        print('RSS unavailable for',team,type(e).__name__)
    time.sleep(.15)
# Multi-source headline agreement is only a research lead, never a verified absence.
pattern=re.compile(r"\\b([A-ZÄÖÜ][a-zäöüßéèáíóú-]+(?:\\s+[A-ZÄÖÜ][a-zäöüßéèáíóú-]+){1,2})\\s+(?:fällt\\s+aus|fehlt\\s+(?:gegen|am|beim)|ist\\s+gesperrt|muss\\s+pausieren)\\b",re.I)
candidates={}
for team,articles in result.items():
    by_name=collections.defaultdict(list)
    for article in articles:
        title=article["title"]
        if re.search(r"\\b(nicht|kein|fraglich|könnte|droht|wohl|angeblich)\\b",title,re.I): continue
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
