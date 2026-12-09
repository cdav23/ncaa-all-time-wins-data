"""NCAA All-Time Wins feed.

Each school's official NCAA all-time wins (record book, through the season in
baseline.json "through") plus this season's wins from ESPN results. Ranks are
compared with the previous morning's run for the up/down/new markers.

Writes feed/latest.json and updates model/state/ranks.json.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINE = os.path.join(HERE, "baseline.json")
RANKS = os.path.join(HERE, "state", "ranks.json")
FEED = os.path.join(HERE, "..", "feed", "latest.json")
ET = ZoneInfo("America/New_York")
SHOW = 14
LEAGUES = {"men": "mens-college-basketball", "women": "womens-college-basketball"}
UA = {"User-Agent": "Mozilla/5.0 (compatible; ncaa-all-time-wins-feed; +https://github.com/cdav23/ncaa-all-time-wins-data)"}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
        except Exception as e:
            print("fetch failed", url, e, flush=True)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable: " + url)


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def season_record(league, team_id, season, before):
    """Wins and losses in completed games (regular season + postseason) played before `before` (ET date)."""
    w = l = 0
    year = None
    for st in (2, 3):
        url = "https://site.api.espn.com/apis/site/v2/sports/basketball/%s/teams/%s/schedule?seasontype=%d" % (league, team_id, st)
        if season:
            url += "&season=%d" % season
        d = get(url)
        year = year or (d.get("season") or {}).get("year")
        for e in d.get("events", []):
            c = e["competitions"][0]
            if not c.get("status", {}).get("type", {}).get("completed"):
                continue
            day = dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(ET).date()
            if day >= before:
                continue
            for t in c["competitors"]:
                if str(t["id"]) == str(team_id):
                    if t.get("winner"):
                        w += 1
                    else:
                        l += 1
    return w, l, year


def fold_season(base, season, today):
    """A season has ended: add its final records into the baseline."""
    for key, league in LEAGUES.items():
        for s in base[key]:
            w, l, _ = season_record(league, s["id"], season, today)
            s["w"] += w
            s["l"] += l
    base["through"] = season
    print("folded season", season, "into the baseline", flush=True)


def rank_rows(rows):
    rows.sort(key = lambda r: (-r["total"], -(r["total"] / max(1, r["total"] + r["losses"])), r["name"]))
    for r in rows:
        r["rank"] = 1 + len([x for x in rows if x["total"] > r["total"]])
        r["tied"] = len([x for x in rows if x["total"] == r["total"]]) > 1
    return rows


def main(seed = False):
    now = dt.datetime.now(ET)
    today = now.date()
    if seed:
        # First run only: rank as of the morning before, so day one has markers to compare.
        today -= dt.timedelta(days = 1)
    thru = today - dt.timedelta(days = 1)
    base = load(BASELINE, None)
    ranks = load(RANKS, {})

    # Which season ESPN is on now; fold any finished seasons into the baseline first.
    _, _, current = season_record(LEAGUES["men"], base["men"][0]["id"], None, today)
    while current and current > base["through"] + 1:
        fold_season(base, base["through"] + 1, today)
        save(BASELINE, base)

    if ranks.get("date") != today.isoformat():
        prev = ranks.get("today", {})
    else:
        prev = ranks.get("prev", {})

    feed = {
        "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "thru": "%s %d" % (MONTHS[thru.month - 1], thru.day),
        "season": "%d-%02d" % (base["through"], (base["through"] + 1) % 100),
    }
    new_ranks = {}
    for key, league in LEAGUES.items():
        rows = []
        for s in base[key]:
            w, l, _ = season_record(league, s["id"], None, today)
            rows.append({"id": s["id"], "name": s["name"], "abbr": s["abbr"], "bg": s["bg"], "fg": s["fg"],
                         "total": s["w"] + w, "losses": s["l"] + l, "rec": "%d-%d" % (w, l)})
        rank_rows(rows)
        new_ranks[key] = {str(r["id"]): r["rank"] for r in rows}
        before = prev.get(key, {})
        out = []
        for r in rows[:SHOW]:
            p = before.get(str(r["id"]))
            item = {"rank": r["rank"], "tied": r["tied"], "name": r["name"], "abbr": r["abbr"],
                    "bg": r["bg"], "fg": r["fg"], "total": r["total"], "rec": r["rec"], "move": 0, "new": False}
            if before:
                if p == None or p > SHOW:
                    item["new"] = True
                else:
                    item["move"] = p - r["rank"]
            out.append(item)
        feed[key] = out
        print(key, [(r["rank"], r["abbr"], r["total"], r["move"], r["new"]) for r in out], flush=True)

    save(FEED, feed)
    save(RANKS, {"date": today.isoformat(), "today": new_ranks, "prev": prev})


if __name__ == "__main__":
    sys.exit(main(seed = len(sys.argv) > 1 and sys.argv[1] == "seed"))
