"""Collect public football headlines without scraping article bodies.
Headlines are leads for manual verification, not confirmed injury/lineup facts.
"""
import json,urllib.request,urllib.parse,xml.etree.ElementTree as ET,datetime,pathlib,time
root=pathlib.Path(__file__).resolve().parents[1]
teams=["Bayern München","Borussia Dortmund","Bayer Leverkusen","RB Leipzig","VfB Stuttgart","Eintracht Frankfurt","Borussia Mönchengladbach","VfL Wolfsburg","SC Freiburg","TSG Hoffenheim","Werder Bremen","1. FC Union Berlin","1. FSV Mainz 05","FC Augsburg","1. FC Heidenheim","FC St. Pauli","Hamburger SV","1. FC Köln","Arsenal","Liverpool","Manchester City","Real Madrid","FC Barcelona","Inter Mailand","Juventus","Paris Saint-Germain"]
result={}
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
            if title and link.startswith('https://'): items.append({"title":title,"url":link,"published":date})
        result[team]=items
    except Exception as e:
        print('RSS unavailable for',team,type(e).__name__)
    time.sleep(.15)
if result:
    (root/'football-news.json').write_text(json.dumps({"updatedAt":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source":"Google News RSS headlines","teams":result},ensure_ascii=False,indent=2)+'\n')
    print('Saved headlines for',len(result),'teams')
else: print('No feeds reachable; existing data preserved')
