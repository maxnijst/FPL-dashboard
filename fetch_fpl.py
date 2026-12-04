"""Haalt de stand en punten per gameweek op voor de FPL-competitie en schrijft data.json."""
import json
import urllib.request

LEAGUE_ID = 624478
BASE = "https://fantasy.premierleague.com/api"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


standings = get(f"{BASE}/leagues-classic/{LEAGUE_ID}/standings/")
teams = []
for t in standings["standings"]["results"]:
    hist = get(f"{BASE}/entry/{t['entry']}/history/")
    teams.append({
        "entry": t["entry"],
        "team": t["entry_name"],
        "manager": t["player_name"],
        "rank": t["rank"],
        "total": t["total"],
        "gameweeks": [
            {"gw": g["event"], "points": g["points"], "hit": g["event_transfers_cost"],
             "total": g["total_points"], "bench": g["points_on_bench"]}
            for g in hist["current"]
        ],
        "chips": [{"chip": c["name"], "gw": c["event"]} for c in hist["chips"]],
    })

with open("data.json", "w", encoding="utf-8") as f:
    json.dump({"league": standings["league"]["name"],
               "updated": standings["last_updated_data"],
               "teams": teams}, f, ensure_ascii=False, indent=2)

print(f"data.json bijgewerkt: {len(teams)} teams")
