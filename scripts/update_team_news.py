"""Update public team-news.json from API-Football, keeping the key private.
Only official lineup data is marked confirmed. Requires repository secret
API_FOOTBALL_KEY. Scheduled GitHub Actions cannot guarantee exact run times.
"""
import json, os, urllib.request, datetime, pathlib
KEY=os.getenv("API_FOOTBALL_KEY","")
if not KEY:
    print("API_FOOTBALL_KEY not configured; leaving existing data unchanged.")
    raise SystemExit(0)
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/"team-news.json"
BASE="https://v3.football.api-sports.io/"
def get(path):
    req=urllib.request.Request(BASE+path,headers={"x-apisports-key":KEY})
    with urllib.request.urlopen(req,timeout=25) as resp:
        data=json.load(resp)
    if data.get("errors"):
        raise RuntimeError("API-Football returned errors: "+str(data["errors"]))
    return data.get("response",[])
now=datetime.datetime.now(datetime.timezone.utc)
# Only query fixtures within the next 48 hours to conserve API quota.
# Team IDs and fixture IDs come from the provider, not OpenLigaDB.
from urllib.parse import quote
today=now.date()
leagues=[78,39,140,135,61] # Bundesliga, PL, La Liga, Serie A, Ligue 1
season=today.year if today.month>=7 else today.year-1
matches={}
for league in leagues:
    try:
        fixtures=get(f"fixtures?league={league}&season={season}&from={today.isoformat()}&to={(today+datetime.timedelta(days=2)).isoformat()}")
    except Exception as exc:
        print("Fixture lookup failed:",league,str(exc))
        continue
    for fixture in fixtures:
        info=fixture.get("fixture",{})
        kickoff=datetime.datetime.fromisoformat(info["date"].replace("Z","+00:00"))
        mins=(kickoff-now).total_seconds()/60
        if mins < -120 or mins > 48*60: continue
        fixture_id=info["id"]
        home=fixture["teams"]["home"]
        away=fixture["teams"]["away"]
        record={"providerFixtureId":fixture_id,"kickoff":info["date"],"homeTeam":home["name"],"awayTeam":away["name"],"source":"API-Football","updatedAt":now.isoformat(),"home":{},"away":{},"verified":False}
        if mins<=240:
            try:
                injuries=get(f"injuries?fixture={fixture_id}")
                record["verified"]=True
                for item in injuries:
                    team_id=item.get("team",{}).get("id")
                    side="home" if team_id==home["id"] else "away" if team_id==away["id"] else None
                    if not side: continue
                    typ=(item.get("player",{}).get("type") or "").lower()
                    name=item.get("player",{}).get("name")
                    if not name: continue
                    field="suspensions" if "suspend" in typ else "injuries"
                    record[side].setdefault(field,[]).append({"name":name,"role":"unknown","verified":True})
            except Exception as exc: print("Injuries unavailable:",fixture_id,str(exc))
        if mins<=75:
            try:
                lineups=get(f"fixtures/lineups?fixture={fixture_id}")
                if lineups: record["verified"]=True
                for team in lineups:
                    team_id=team.get("team",{}).get("id")
                    side="home" if team_id==home["id"] else "away" if team_id==away["id"] else None
                    if not side: continue
                    xi=[p.get("player",{}).get("name") for p in team.get("startXI",[]) if p.get("player",{}).get("name")]
                    if len(xi)==11:
                        record[side]["lineup"]=xi
                        record[side]["confirmed"]=True
            except Exception as exc: print("Lineup unavailable:",fixture_id,str(exc))
        matches[str(fixture_id)]=record
# Do not replace verified data with an empty file on API failure.
if matches:
    OUT.write_text(json.dumps({"updatedAt":now.isoformat(),"matches":matches},ensure_ascii=False,indent=2)+"\n")
    print("Updated",len(matches),"fixtures")
else:
    print("No fixtures available; leaving existing feed unchanged.")
