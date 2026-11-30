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


# profile + badges parsing
p = collect.parse_profile((FIX / "profile.xml").read_text("utf-8"))
check("profile steamid", p["steamid"] == "76561198168227104")
check("profile avatar", p["avatar"].startswith("https://"))
b = collect.parse_badges((FIX / "badges.html").read_text("utf-8"))
check("badges level", b["level"] == 94)
check("badges xp", b["xp"] == 49801 and b["xp_to_next"] == 199)
check("badges rows", len(b["badges"]) >= 3)
first = b["badges"][1]
check("game badge appid", first["appid"] == 4844660)
check("badge icon", first["icon"].endswith(".png"))
check("badge detail", "XP" in first["detail"])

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
collect.NOTES = tmp / "notes.json"
collect.KEY = "test"
collect.TAG_NAMES.update({19: "Экшен"})
owned = [{"appid": 10, "name": "Game A", "playtime_forever": 120, "rtime_last_played": 1},
         {"appid": 20, "name": "Game B", "playtime_forever": 5},
         {"appid": 40, "name": "Game C", "playtime_forever": 0}]


RELEASE = [2000]


def fake_get(url, params=None, as_json=True, retries=3):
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
                                              "release": {"steam_release_date": RELEASE[0], "is_coming_soon": True}}
                                             for a in ids]}}
    if "GetOwnedGames" in url and params.get("steamid") == "F1":
        return {"response": {"games": [{"appid": 10}, {"appid": 999}]}}
    if "GetOwnedGames" in url and params.get("steamid") == "F3":
        return {"response": {}}
    if "GetOwnedGames" in url:
        return {"response": {"games": owned}}
    if "GetFriendList" in url:
        return {"friendslist": {"friends": [{"steamid": s, "friend_since": 1} for s in ("F1", "F2", "F3")]}}
    if "GetPlayerSummaries" in url:
        return {"response": {"players": [
            {"steamid": "F1", "personaname": "Pal", "communityvisibilitystate": 3},
            {"steamid": "F2", "personaname": "Hidden", "communityvisibilitystate": 1},
            {"steamid": "F3", "personaname": "NoGames", "communityvisibilitystate": 3}]}}
    if "GetPlayerAchievements" in url and params.get("appid") == 20:
        raise RuntimeError("steam 500")
    if "GetPlayerAchievements" in url:
        return {"playerstats": {"success": True, "achievements": [
            {"apiname": "A1", "achieved": 1, "unlocktime": 9, "name": "First"},
            {"apiname": "A2", "achieved": 0, "unlocktime": 0, "name": "Second", "description": "Do it"}]}}
    if "GetSchemaForGame" in url:
        return {"game": {"availableGameStats": {"achievements": [{"name": "A1", "icon": "https://cdn.x/steamcommunity/public/images/apps/10/i.jpg"}]}}}
    if "GetGlobalAchievement" in url:
        return {"achievementpercentages": {"achievements": [{"name": "A1", "percent": "3.5"}]}}
    if "GetNumberOfCurrentPlayers" in url:
        if params.get("appid") == 20:
            raise RuntimeError("steam 500")
        return {"response": {"player_count": 1234, "result": 1}}
    if "GetNewsForApp" in url:
        return {"appnews": {"newsitems": [
            {"title": "Patch 2", "url": "u2", "date": 300, "feed_type": 1},
            {"title": "Review", "url": "u3", "date": 400, "feed_type": 0},
            {"title": "Patch 1", "url": "u1", "date": 200, "feed_type": 1},
            {"title": "Old", "url": "u0", "date": 1, "feed_type": 1}]}}
    if "GetUserFiles" in url:
        return {"response": {"publishedfiledetails": [
            {"publishedfileid": "1", "consumer_appid": 10, "file_url": "pub", "visibility": 0},
            {"publishedfileid": "2", "consumer_appid": 10, "file_url": "friends", "visibility": 1},
            {"publishedfileid": "3", "consumer_appid": 10, "file_url": "private", "visibility": 2}]}}
    raise AssertionError(url)


collect.get = fake_get
collect.time.sleep = lambda s: None
s = collect.run()
check("run without errors", s["errors"] == [])
lib = json.loads((tmp / "library.json").read_text("utf-8"))
check("library sorted", lib["games"][0]["appid"] == 10)
ach = json.loads((tmp / "achievements.json").read_text("utf-8"))
check("achievements counted", ach["10"]["got"] == 1 and ach["10"]["total"] == 2)
check("rare pct", ach["10"]["list"][0]["pct"] == 3.5 and ach["10"]["list"][0]["icon"] == "10/i.jpg" and len(ach["10"]["list"]) == 1)
check("hunting list", ach["10"]["todo"][0]["name"] == "Second" and ach["10"]["todo"][0]["desc"] == "Do it")
check("easiest locked first", [t["api"] for t in collect.fetch_achievements(10, {})["todo"]] == ["A2"])
fr = json.loads((tmp / "friends.json").read_text("utf-8"))["friends"]
check("friends: only public with shared games, only shared appids", [(f["name"], f["common"]) for f in fr] == [("Pal", [10])])
check("game without playtime skipped", "40" not in ach)
check("broken game skipped, rest saved", "20" not in ach and s["ach_skipped"] == ["Game B"])
sh = json.loads((tmp / "screenshots.json").read_text("utf-8"))
check("only public screenshots", [x["src"] for x in sh] == ["pub"])
w = json.loads((tmp / "wishlist.json").read_text("utf-8"))
check("wishlist price", w["items"][0]["price"]["final"] == 999 and w["history"]["30"][0][1] == 999)
meta = json.loads((tmp / "meta.json").read_text("utf-8"))
check("meta tags", meta["10"]["tags"] == ["Экшен"])
onl = json.loads((tmp / "online.json").read_text("utf-8"))
check("online sampled for multiplayer games only", list(onl) == ["10"] and onl["10"][0][1] == 1234)
hist = {}
for i in range(130):
    collect.add_online(hist, 1, f"d{i:03}", i)
collect.add_online(hist, 1, "d129", 999)
check("online history trimmed and same day replaced", len(hist["1"]) == 120 and hist["1"][-1] == ["d129", 999] and hist["1"][0][0] == "d010")
check("meta price/review/coop", meta["10"]["price"] == 999 and meta["10"]["review"] == 93 and meta["10"]["coop"] and not meta["20"]["coop"])

news = json.loads((tmp / "news.json").read_text("utf-8"))["games"]
check("news: official only, newer than last launch, newest first", [n["title"] for n in news["10"]["items"]] == ["Patch 2", "Patch 1"] and news["10"]["count"] == 2)
check("news: never launched game skipped", "20" not in news and "40" not in news)
g = [{"appid": 1, "minutes": 10, "last_played": 0}, {"appid": 2, "minutes": 999, "last_played": 5}, {"appid": 3, "minutes": 50, "last_played": 7}]
check("news targets: marked first, then most played", [x["appid"] for x in collect.news_targets(g, {"1": {"status": "next"}, "3": {"status": "done"}})] == [1, 2, 3])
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
