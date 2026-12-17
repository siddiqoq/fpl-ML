import sys

import requests

from conn import get_conn
from ingest import season_label

# Cheap pre-check for the scheduled ingest (scheduler/update_db.sh): one bootstrap-static request
# plus one query. Exits 0 if FPL has a finished + data_checked gameweek that isn't in the DB yet
# (same rule as load_current.py), NOTHING_NEW otherwise, so load_current.py and its ingest_runs row
# only happen when there is something to load.

API = "https://fantasy.premierleague.com/api"
NOTHING_NEW = 10

events = requests.get(f"{API}/bootstrap-static/", timeout=30).json()["events"]
season = season_label(int(events[0]["deadline_time"][:4]))
complete = {e["id"] for e in events if e["finished"] and e["data_checked"]}

conn = get_conn()
cur = conn.cursor()
cur.execute("SELECT DISTINCT gameweek FROM player_fixture_stats WHERE season = %s", (season,))
loaded = {row[0] for row in cur.fetchall()}
conn.close()

new = sorted(complete - loaded)
if not new:
    print(f"{season}: nothing new (latest finalised GW {max(complete, default='none')})")
    sys.exit(NOTHING_NEW)
print(f"{season}: new finalised GWs {new}")
