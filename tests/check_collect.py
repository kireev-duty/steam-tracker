"""Offline checks for collect.py: python tests/check_collect.py"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(ROOT))
import collect  # noqa: E402

fails = 0


def check(name, cond):
    global fails
    print(("ok   " if cond else "FAIL ") + name)
    fails += not cond


# profile + level parsing
p = collect.parse_profile((FIX / "profile.xml").read_text("utf-8"))
check("profile steamid", p["steamid"] == "76561198168227104")
check("profile avatar", p["avatar"].startswith("https://"))
b = collect.parse_level((FIX / "badges.html").read_text("utf-8"))
check("badges level", b["level"] == 94)
check("badges xp", b["xp"] == 49801 and b["xp_to_next"] == 199)

# prices
item = {"best_purchase_option": {"final_price_in_cents": "599", "original_price_in_cents": "1999",
                                 "discount_pct": 70, "formatted_final_price": "$5.99"}}
pr = collect.price_from_item(item)
check("price parse", pr["final"] == 599 and pr["original"] == 1999 and pr["discount"] == 70)
check("no price", collect.price_from_item({}) is None)

# deltas and play day
check("delta", collect.daily_delta({"1": 100, "2": 50}, {"1": 160, "2": 50, "3": 30}) == {"1": 60})
import datetime as dt  # noqa: E402
night = dt.datetime(2026, 11, 28, 0, 5, tzinfo=dt.timezone.utc)  # 03:05 MSK
check("play day is previous evening", collect.play_day(night) == "2026-11-27")

# full run with a fake network and a key
tmp = Path(tempfile.mkdtemp())
collect.DATA = tmp
collect.KEY = "test"
collect.TAG_NAMES.update({19: "Экшен"})
owned = [{"appid": 10, "name": "Game A", "playtime_forever": 120, "rtime_last_played": 1},
         {"appid": 20, "name": "Game B", "playtime_forever": 5},
         {"appid": 40, "name": "Game C", "playtime_forever": 0}]


RELEASE = [2000]


def STORE_HIT(appid, pct, cnt, released, tag=19):
    return {"appid": appid, "name": f"Hit {appid}", "tags": [{"tagid": tag}],
            "reviews": {"summary_filtered": {"percent_positive": pct, "review_count": cnt}},
            "release": {"steam_release_date": released}}


def fake_get(url, params=None, as_json=True, retries=3):
    if "ResolveVanityURL" in url:
        return {"response": {"success": 1, "steamid": "76561190000000002"} if params["vanityurl"] == "pal" else {"success": 42}}
    if "GetPlayerSummaries" in url:
        return {"response": {"players": [{"personaname": "Pal " + params["steamids"][-1], "avatarfull": "a.jpg"}]}}
    if "GetOwnedGames" in url and params.get("steamid") == "76561190000000002":
        return {"response": {"games": [{"appid": 10, "playtime_forever": 5, "name": "Game A"}, {"appid": 77, "playtime_forever": 900, "name": "His"}]}}
    if "GetOwnedGames" in url and params.get("steamid") == "76561190000000003":
        return {"response": {}}
    if url.endswith("/?xml=1"):
        return (FIX / "profile.xml").read_text("utf-8")
    if url.endswith("/badges/"):
        return (FIX / "badges.html").read_text("utf-8")
    if "GetWishlist" in url:
        return {"response": {"items": [{"appid": 30, "priority": 1, "date_added": 5}]}}
    if "GetItems" in url:
        ids = [i["appid"] for i in json.loads(params["input_json"])["ids"]]
        return {"response": {"store_items": [{"appid": a, "name": f"App {a}", "tags": [{"tagid": 19}],
                                              "best_purchase_option": {"final_price_in_cents": "999"},
                                              "reviews": {"summary_filtered": {"percent_positive": 93, "review_count": 500}},
                                              "categories": {"supported_player_categoryids": [2, 1, 38] if a == 10 else [2]},
                                              "basic_info": {"developers": [{"name": "Dev One"}, {"name": "Dev One (Mac)"}]},
                                              "supported_languages": [{"elanguage": 8, "supported": a == 10}],
                                              "release": {"steam_release_date": RELEASE[0], "is_coming_soon": True}}
                                             for a in ids]}}
    if "GetOwnedGames" in url:
        return {"response": {"games": owned}}
    if "GetPlayerAchievements" in url and params.get("appid") == 20:
        raise RuntimeError("steam 500")
    if "GetPlayerAchievements" in url and params.get("appid") == 40:
        return {"playerstats": {"success": True, "achievements": [{"apiname": "B1", "achieved": 0}]}}
    if "GetPlayerAchievements" in url:
        return {"playerstats": {"success": True, "achievements": [
            {"apiname": "A1", "achieved": 1, "unlocktime": 9, "name": "First"},
            {"apiname": "A2", "achieved": 0, "unlocktime": 0, "name": "Second", "description": "Do it"},
            {"apiname": "A3", "achieved": 0, "unlocktime": 0, "name": "Old"}]}}
    if "GetGameAchievements" in url and params["appid"] == 40:
        return {"response": {"achievements": [{"internal_name": "B1", "localized_name": "Mod one", "player_percent_unlocked": "1.0"}],
                             "groups": [{"groupid": 0, "localized_name": "", "dlcappid": 0}]}}
    if "GetGameAchievements" in url:
        return {"response": {"achievements": [
            {"internal_name": "A1", "localized_name": "First", "localized_desc": "Start", "icon": "i.jpg", "icon_gray": "g.jpg",
             "player_percent_unlocked": "3.5", "groupid": 0},
            {"internal_name": "A2", "localized_name": "Second", "localized_desc": "Do it", "icon": "j.jpg", "hidden": True,
             "player_percent_unlocked": "50", "groupid": 1},
            {"internal_name": "A3", "localized_name": "Old", "archived": True, "player_percent_unlocked": "80", "groupid": 0}],
            "groups": [{"groupid": 0, "localized_name": "", "dlcappid": 0, "order": 0},
                       {"groupid": 1, "localized_name": "DLC One", "dlcappid": 11, "order": 1}]}}
    if "IStoreQueryService/Query" in url:
        return {"response": {"store_items": [STORE_HIT(50, 95, 9000, 1), STORE_HIT(10, 99, 9000, 1)]}}
    if "search/results" in url:
        if params["developer"] == "Broken Dev":
            raise RuntimeError("steam 429")
        return {"results_html": '<a data-ds-appid="60" href="#"></a><a data-ds-appid="10" href="#"></a><a data-ds-appid="61" href="#"></a>'}
    if "GetUserFiles" in url:
        return {"response": {"publishedfiledetails": [
            {"publishedfileid": "1", "consumer_appid": 10, "file_url": "pub", "visibility": 0},
            {"publishedfileid": "2", "consumer_appid": 10, "file_url": "friends", "visibility": 1},
            {"publishedfileid": "3", "consumer_appid": 10, "file_url": "private", "visibility": 2}]}}
    raise AssertionError(url)


collect.get = fake_get
collect.time.sleep = lambda s: None
collect.NOTES = tmp / "notes.json"
collect.FRIENDS = tmp / "friends-list.json"
collect.SERIES = tmp / "series.json"
collect.SERIES.write_text(json.dumps({"studios": {"skip": r"\(mac\)", "alias": {}}, "series": [
    {"name": "Saga", "games": [{"t": "One", "ids": [61, 10]}, {"t": "Two", "ids": [70]}]}]}), "utf-8")
collect.FRIENDS.write_text(json.dumps(["https://steamcommunity.com/id/pal/", "76561190000000003", "nobody"]), "utf-8")
s = collect.run()
check("run without errors", s["errors"] == [])
lib = json.loads((tmp / "library.json").read_text("utf-8"))
check("library sorted", lib["games"][0]["appid"] == 10)
ach = json.loads((tmp / "achievements.json").read_text("utf-8"))
check("achievements counted", ach["10"]["got"] == 1 and ach["10"]["total"] == 2)
check("rare pct", ach["10"]["list"][0]["pct"] == 3.5 and ach["10"]["list"][0]["icon"] == "10/i.jpg" and len(ach["10"]["list"]) == 1)
check("hunting list", ach["10"]["todo"][0]["name"] == "Second" and ach["10"]["todo"][0]["desc"] == "Do it")
check("easiest locked first", [t["api"] for t in collect.fetch_achievements(10)[0]["todo"]] == ["A2"])
check("retired locked achievement not counted", all(r[0] != "A3" for r in collect.fetch_achievements(10)[1]["a"]))
found = collect.build_search()["10"]
check("search index: name, desc, pct, time, hidden", [r[0] for r in found] == [r[1] for r in collect.fetch_achievements(10)[1]["a"]] and all(len(r) == 5 for r in found))
icons = json.loads((tmp / "ach-icons.json").read_text("utf-8"))["10"]
check("search icons: colour when unlocked, gray when locked",
      icons == [r[3] if r[6] else r[4] or r[3] for r in collect.fetch_achievements(10)[1]["a"]] and icons[0] == "i.jpg")
check("sets: base game and dlc", ach["10"]["sets"] == [{"id": 0, "name": "", "dlc": 0, "got": 1, "total": 1},
                                                      {"id": 1, "name": "DLC One", "dlc": 11, "got": 0, "total": 1}])
full = json.loads((tmp / "ach" / "10.json").read_text("utf-8"))["a"]
check("full list: hidden desc, gray icon, time, set", full[0][4] == "g.jpg" and full[0][6] == 9 and full[1][2] == "Do it" and full[1][7] == 1 and full[1][8] == 1)
check("unplayed game listed too, one set means no sets key", ach["40"]["got"] == 0 and ach["40"]["total"] == 1 and "sets" not in ach["40"])
check("broken game skipped, rest saved", "20" not in ach and s["ach_skipped"] == ["Game B"])
sh = json.loads((tmp / "screenshots.json").read_text("utf-8"))
check("only public screenshots", [x["src"] for x in sh] == ["pub"])
w = json.loads((tmp / "wishlist.json").read_text("utf-8"))
check("wishlist price", w["items"][0]["price"]["final"] == 999 and w["history"]["30"][0][1] == 999)
meta = json.loads((tmp / "meta.json").read_text("utf-8"))
check("meta tags", meta["10"]["tags"] == ["Экшен"])
check("meta price/review/coop", meta["10"]["price"] == 999 and meta["10"]["review"] == 93 and meta["10"]["coop"] and not meta["20"]["coop"])

check("meta developers, single-player, russian", meta["10"]["devs"][0] == "Dev One" and meta["10"]["single"] and meta["10"]["ru"] and not meta["20"]["ru"])

st = json.loads((tmp / "studios.json").read_text("utf-8"))
check("studios: porter skipped, owned games and their other editions hidden", [(x["name"], x["games"]) for x in st["studios"]] == [("Dev One", [60])])
check("series: unowned parts have store info", set(st["info"]) == {"60", "61", "70"} and st["info"]["70"]["price"]["final"] == 999)
gs = [{"appid": 1, "minutes": 60000}, {"appid": 2, "minutes": 3000}, {"appid": 3, "minutes": 0}]
ts = collect.top_studios(gs, {"1": {"devs": ["Online"]}, "2": {"devs": ["Loved", "Loved Inc."]}, "3": {"devs": ["Idle"]}},
                         {"1": {"tier": "C"}, "2": {"tier": "S"}}, {"alias": {"Loved Inc.": "Loved"}})
check("studios: tier beats endless hours, alias merged once, unplayed left out",
      [x["name"] for x in ts] == ["Loved", "Online"] and ts[0]["devs"] == ["Loved", "Loved Inc."] and ts[0]["score"] == 21.2)
rel = lambda d, soon=False: {"release": {"date": d, "soon": soon}, "reviews": 900}
check("studio games: announced first, then newest, nothing dropped but the owned",
      collect.pick_studio_games([1, 2, 3, 4, 5], {1: rel(5), 2: rel(9), 3: rel(None, True), 4: {**rel(7), "reviews": 10}, 5: rel(8)}, {5}) == [3, 2, 4, 1])
pages = {0: {"total_count": 130, "results_html": 'data-ds-appid="1"'}, 100: {"total_count": 130, "results_html": 'data-ds-appid="2"'}}
collect.get = lambda url, params: pages[params["start"]]
check("studio games: every page of the store search is read", collect.dev_appids("Big") == [1, 2])
collect.get = fake_get
real = json.loads((ROOT / "series.json").read_text("utf-8"))["series"]
check("series.json: every part has a title and ids, no part listed twice",
      all(g["t"] and g["ids"] for x in real for g in x["games"]) and all(len({g["t"] for g in x["games"]}) == len(x["games"]) for x in real))

fr = json.loads((tmp / "friends.json").read_text("utf-8"))["friends"]
check("friends: link resolved, games sorted by hours", fr[0]["steamid"] == "76561190000000002" and fr[0]["name"] == "Pal 2" and fr[0]["games"][0] == [77, 900, "His"])
check("friends: hidden library, unknown name", fr[1]["private"] and fr[1]["games"] == [] and "error" in fr[2])
check("friend id from a profiles link", collect.friend_id("https://steamcommunity.com/profiles/76561190000000009/") == "76561190000000009")

rc = json.loads((tmp / "recs.json").read_text("utf-8"))
check("suggestions skip owned games", [r["appid"] for r in rc["add"]] == [50] and rc["add"][0]["like"]["appid"] == 10 and rc["add"][0]["genre"] == "Экшен")

# suggestion picking: thresholds, recent -> missed, owned skipped, genres share slots
now_ts = 1_800_000_000
day = 86400
like = {"appid": 1, "name": "Mine"}
cands = [(STORE_HIT(101, 96, 20000, now_ts - 3000 * day), "A", like),
         (STORE_HIT(102, 89, 90000, now_ts - 3000 * day), "A", like),   # below 90%
         (STORE_HIT(103, 97, 3000, now_ts - 3000 * day), "A", like),    # old and too few reviews
         (STORE_HIT(104, 94, 1500, now_ts - 100 * day), "A", like),     # recent -> missed
         (STORE_HIT(105, 99, 50000, now_ts - 3000 * day), "B", like),
         (STORE_HIT(106, 99, 50000, now_ts - 3000 * day), "B", like),   # owned
         (STORE_HIT(107, 98, 40000, now_ts - 3000 * day), "B", like)]
pk = collect.pick_recs(cands, {106}, now_ts, keep=2)
check("suggestions: add list, one per genre with keep=2", [r["appid"] for r in pk["add"]] == [105, 101])
check("suggestions: recent good game goes to missed", [r["appid"] for r in pk["missed"]] == [104])
pool = collect.pick_recs(cands, {106}, now_ts)
check("suggestions: big pool keeps every good one", [r["appid"] for r in pool["add"]] == [105, 107, 101] and "coop" in pool["add"][0])

# manual run from the page: suggestions only, one page deeper, "not interested" skipped
QUERIES = []
real_get = collect.get
def recs_get(url, params=None, as_json=True, retries=3):
    if "IStoreQueryService/Query" in url:
        QUERIES.append(json.loads(params["input_json"])["query"]["start"])
    return real_get(url, params, as_json, retries)
collect.get = recs_get
collect.NOTES = tmp / "notes.json"
lib_before = (tmp / "library.json").read_text("utf-8")
collect.ONLY = "recs"
try:
    collect.NOTES.write_text(json.dumps({"50": {"nope": 1}}), "utf-8")
    s2 = collect.run()
    rc2 = json.loads((tmp / "recs.json").read_text("utf-8"))
    check("only recs: no errors, page 1, start 300", s2["errors"] == [] and rc2["page"] == 1 and set(QUERIES) == {300})
    check("only recs: not interested skipped", rc2["add"] == [])
    check("only recs: other files untouched", (tmp / "library.json").read_text("utf-8") == lib_before)
    collect.run(); collect.run()
    check("only recs: pages wrap around", json.loads((tmp / "recs.json").read_text("utf-8"))["page"] == 0)
finally:
    collect.ONLY = ""
    collect.get = real_get
check("wishlist release stored", w["items"][0]["release"]["soon"] and w["items"][0]["release"]["date"] == 2000 and "moved" not in w["items"][0]["release"])
r1 = {"date": 100, "soon": True, "show": "date_full", "text": ""}
moved = collect.release_change(r1, {**r1, "date": 200}, "2026-12-01")
check("release moved", moved["moved"] == {"from": 100, "on": "2026-12-01"})
check("release moved flag kept", collect.release_change(moved, {**r1, "date": 200}, "2026-12-02")["moved"]["on"] == "2026-12-01")
check("release out", collect.release_change(r1, {**r1, "soon": False}, "2026-12-03")["out"] == "2026-12-03")
check("first sight, no flags", set(collect.release_change(None, r1, "x")) == set(r1))

# second day: playtime grows -> daily delta appears
snap_dir = tmp / "snapshots"
old = next(snap_dir.glob("*.json"))
old.rename(snap_dir / "2000-01-01.json")
owned[0]["playtime_forever"] = 180
RELEASE[0] = 3000
collect.run()
daily = json.loads((tmp / "daily.json").read_text("utf-8"))
w2 = json.loads((tmp / "wishlist.json").read_text("utf-8"))["items"][0]["release"]
check("release shift caught between runs", w2["date"] == 3000 and w2["moved"]["from"] == 2000)
for i in range(10):
    (snap_dir / f"1999-01-{i + 10}.json").write_text("{}", "utf-8")
collect.prune_snapshots()
left = sorted(x.stem for x in snap_dir.glob("*.json"))
check("snapshots trimmed to the last 7", len(left) == 7 and left[-1] > "2000")
check("daily delta recorded", sum(v.get("10", 0) for v in daily.values()) == 60)

# genres: weights sum to 1, earlier tags weigh more, no genre tags -> nothing
import card
gw = card.genres_of({"tags": ["Для одного игрока", "Шутер", "Ролевая игра", "Шутер от первого лица"]})
check("genre weights sum to 1", abs(sum(gw.values()) - 1) < 1e-9)
check("synonym tags merge, first tag leads", set(gw) == {"Шутер", "Ролевая игра"} and gw["Шутер"] > gw["Ролевая игра"])
check("no genre tags, no genres", card.genres_of({"tags": ["Инди"]}) == {} and card.genres_of({}) == {})
dn = card.dna([{"appid": 1, "minutes": 600}, {"appid": 2, "minutes": 0}], {"1": {"tags": ["Гонки", "Спорт"]}})
check("dna shares sum to 1", abs(sum(p for _, p in dn) - 1) < 1e-9 and dn[0][0] == "Гонки")

shutil.rmtree(tmp)
print("\nall good" if not fails else f"\n{fails} failed")
sys.exit(1 if fails else 0)
