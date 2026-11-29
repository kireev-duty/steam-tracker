"""Daily Steam library collector.

Writes JSON files into data/ for the dashboard (index.html).
Works partially without a key (profile, badges, wishlist, tags);
the library, achievements and screenshots need STEAM_API_KEY.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

STEAM_ID = os.environ.get("STEAM_ID", "76561198168227104")
VANITY = os.environ.get("STEAM_VANITY", "bratosabra")
COUNTRY = os.environ.get("STEAM_COUNTRY", "US")
KEY = os.environ.get("STEAM_API_KEY", "").strip()

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"  # checkout of the "data" branch, see the workflow
NOTES = ROOT / "notes.json"  # edited by hand, lives in main
API = "https://api.steampowered.com"
COMMUNITY = f"https://steamcommunity.com/id/{VANITY}"
MSK = dt.timezone(dt.timedelta(hours=3))
UA = {"User-Agent": "steam-tracker/1.0 (+github.com)"}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def get(url, params=None, as_json=True, retries=3):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    shown = re.sub(r"key=[^&]+", "key=***", url)
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read().decode("utf-8", "replace")
            return json.loads(body) if as_json else body
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404):
                raise
            log(f"  {e.code} on {shown}, retry {attempt + 1}")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            log(f"  {e!r} on {shown}, retry {attempt + 1}")
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"failed: {shown}")


def api(path, **params):
    if KEY:
        params["key"] = KEY
    return get(f"{API}/{path}/", params)


def load(name, default):
    p = DATA / name
    if p.exists():
        return json.loads(p.read_text("utf-8"))
    return default


def save(name, obj):
    p = DATA / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True), "utf-8")


def weekly_day(today):
    return dt.date.fromisoformat(today).weekday() == 0 or os.environ.get("FULL_REFRESH") == "1"


def play_day(now):
    # cron runs ~03:00 MSK, so play counted in this run belongs to the previous evening
    return (now.astimezone(MSK) - dt.timedelta(hours=6)).date().isoformat()


# ---------- profile & badges (no key) ----------

def tag(xml, name):
    m = re.search(rf"<{name}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{name}>", xml, re.S)
    return m.group(1).strip() if m else ""


def parse_profile(xml):
    return {
        "steamid": tag(xml, "steamID64"),
        "name": tag(xml, "steamID"),
        "avatar": tag(xml, "avatarFull"),
        "member_since": tag(xml, "memberSince"),
        "online": tag(xml, "onlineState"),
        "privacy": tag(xml, "privacyState"),
        "in_game": tag(xml, "gameName") if "<inGameInfo>" in xml else "",
    }


def clean(s):
    return html.unescape(re.sub(r"<[^>]+>|&nbsp;", " ", s)).split()


def parse_badges(page):
    out = {"level": None, "xp": None, "xp_to_next": None, "badges": []}
    m = re.search(r'friendPlayerLevelNum">(\d+)', page)
    if m:
        out["level"] = int(m.group(1))
    m = re.search(r'profile_xp_block_xp">XP ([\d,]+)', page)
    if m:
        out["xp"] = int(m.group(1).replace(",", ""))
    m = re.search(r'profile_xp_block_remaining">([\d,]+) XP', page)
    if m:
        out["xp_to_next"] = int(m.group(1).replace(",", ""))
    seen = set()
    for chunk in re.split(r'(?=<div id="badge_[a-z]+_)', page)[1:]:
        bid = re.match(r'<div id="(badge_[a-z0-9_]+)"', chunk).group(1)
        if bid in seen or "badge_info_unlocked" not in chunk:
            continue
        seen.add(bid)
        icon = re.search(r'data-delayed-image="([^"]+)"[^>]*class="badge_icon"', chunk)
        title = re.search(r'badge_info_title">(.*?)</div>', chunk, re.S)
        group = re.search(r'class="badge_title">(.*?)<', chunk, re.S)
        level = re.search(r'badge_info_title">.*?</div>\s*<div>(.*?)</div>', chunk, re.S)
        unlocked = re.search(r'badge_info_unlocked">(.*?)</div>', chunk, re.S)
        link = re.search(r'badge_row_overlay" href="([^"]+)"', chunk)
        appid = re.match(r"badge_gamebadge_(\d+)_", bid)
        level_words = clean(level.group(1)) if level else []
        out["badges"].append({
            "id": bid,
            "appid": int(appid.group(1)) if appid else None,
            "name": " ".join(clean(title.group(1))) if title else "",
            "group": " ".join(clean(group.group(1))) if group else "",
            "detail": " ".join(level_words),
            "unlocked": " ".join(clean(unlocked.group(1))).replace("Unlocked ", "") if unlocked else "",
            "icon": icon.group(1) if icon else "",
            "link": link.group(1) if link else "",
            "foil": "_1_1" in bid,
        })
    return out


# ---------- store metadata (no key) ----------

TAG_NAMES = {}


def tag_names():
    if not TAG_NAMES:
        r = get(f"{API}/IStoreService/GetTagList/v1/", {"language": "russian"})
        TAG_NAMES.update({t["tagid"]: t["name"] for t in r["response"]["tags"]})
    return TAG_NAMES


def store_items(appids, prices=True):
    """Batch IStoreBrowseService/GetItems: names, tags, capsules, reviews, release, prices."""
    out = {}
    req_data = {"include_assets": True, "include_tag_count": 8, "include_basic_info": False,
                "include_reviews": True, "include_release": True}
    if prices:
        req_data["include_all_purchase_options"] = True
    ids = list(appids)
    for i in range(0, len(ids), 50):
        body = {
            "ids": [{"appid": a} for a in ids[i:i + 50]],
            "context": {"language": "russian", "country_code": COUNTRY},
            "data_request": req_data,
        }
        r = get(f"{API}/IStoreBrowseService/GetItems/v1/", {"input_json": json.dumps(body)})
        for it in r.get("response", {}).get("store_items", []):
            out[it.get("appid") or it.get("id")] = it
        time.sleep(0.5)
    return out


def asset_url(item, field):
    a = item.get("assets") or {}
    if not a.get(field) or not a.get("asset_url_format"):
        return ""
    path = a["asset_url_format"].replace("${FILENAME}", a[field])
    return "https://shared.fastly.steamstatic.com/store_item_assets/" + path


COOP = {9, 38, 39, 48}  # Co-op, Online, Split Screen, LAN (IStoreBrowseService/GetStoreCategories)
MULTI = {1, 9, 20, 27, 36, 37, 38, 39, 47, 48, 49}


def meta_from_item(item):
    names = tag_names()
    players = set((item.get("categories") or {}).get("supported_player_categoryids", []))
    review = (item.get("reviews") or {}).get("summary_filtered") or {}
    price = price_from_item(item)
    return {
        "tags": [names.get(t["tagid"], str(t["tagid"])) for t in item.get("tags", [])][:8],
        "capsule": asset_url(item, "main_capsule"),
        "is_free": bool(item.get("is_free")),
        "released": (item.get("release") or {}).get("steam_release_date"),
        "price": price["original"] if price else None,
        "review": review.get("percent_positive"),
        "reviews": review.get("review_count"),
        "coop": bool(players & COOP),
        "multi": bool(players & MULTI),
    }


def price_from_item(item):
    p = item.get("best_purchase_option") or {}
    if "final_price_in_cents" not in p:
        return None
    return {
        "final": int(p["final_price_in_cents"]),
        "original": int(p.get("original_price_in_cents") or p["final_price_in_cents"]),
        "discount": int(p.get("discount_pct") or 0),
        "text": p.get("formatted_final_price", ""),
        "text_original": p.get("formatted_original_price", ""),
    }


def release_info(item):
    r = item.get("release") or {}
    return {"date": r.get("steam_release_date"), "soon": bool(r.get("is_coming_soon")),
            "show": r.get("coming_soon_display", ""), "text": r.get("custom_release_date_message", "")}


def release_change(old, new, today):
    """Carry 'moved' and 'out' flags from the previous run: a date shift or leaving coming soon."""
    out = dict(new)
    old = old or {}
    if old.get("moved"):
        out["moved"] = old["moved"]
    if old.get("out"):
        out["out"] = old["out"]
    if old.get("soon") and new["soon"] and old.get("date") and new["date"] and old["date"] != new["date"]:
        out["moved"] = {"from": old["date"], "on": today}
    if old.get("soon") and not new["soon"]:
        out["out"] = today
    return out


# ---------- library (key) ----------

def fetch_owned():
    r = api("IPlayerService/GetOwnedGames/v1", steamid=STEAM_ID, include_appinfo=1,
            include_played_free_games=1, skip_unvetted_apps=0)
    games = r.get("response", {}).get("games")
    if games is None:
        raise RuntimeError("GetOwnedGames returned nothing: set Steam privacy 'Game details' to Public")
    return games


def update_library(games, prev_lib, today):
    prev = {g["appid"]: g for g in prev_lib.get("games", [])}
    out = []
    for g in games:
        old = prev.get(g["appid"], {})
        out.append({
            "appid": g["appid"],
            "name": g.get("name") or old.get("name") or str(g["appid"]),
            "minutes": g.get("playtime_forever", 0),
            "minutes_2w": g.get("playtime_2weeks", 0),
            "last_played": g.get("rtime_last_played", 0),
            "icon": g.get("img_icon_url", ""),
            "first_seen": old.get("first_seen") or (today if prev else None),
        })
    out.sort(key=lambda x: -x["minutes"])
    return {"updated": today, "games": out}


def daily_delta(prev_snap, snap):
    delta = {}
    for appid, minutes in snap.items():
        d = minutes - prev_snap.get(appid, 0)
        if d > 0 and appid in prev_snap:
            delta[appid] = d
    return delta


SNAP_KEEP = 7


def latest_snapshot(before):
    snaps = sorted((DATA / "snapshots").glob("*.json"))
    snaps = [p for p in snaps if p.stem < before]
    return json.loads(snaps[-1].read_text("utf-8")) if snaps else None


def prune_snapshots(keep=SNAP_KEEP):
    # only the latest one is needed for the delta, history lives in daily.json
    for p in sorted((DATA / "snapshots").glob("*.json"))[:-keep]:
        p.unlink()


# ---------- achievements (key) ----------

def fetch_achievements(appid, cache):
    try:
        mine = api("ISteamUserStats/GetPlayerAchievements/v1", steamid=STEAM_ID, appid=appid, l="russian")
    except urllib.error.HTTPError:
        return None  # no stats for this game
    ps = mine.get("playerstats", {})
    if not ps.get("success") or not ps.get("achievements"):
        return None
    all_ach = ps["achievements"]
    unlocked = [a for a in all_ach if a.get("achieved")]
    locked = [a for a in all_ach if not a.get("achieved")]
    try:
        g = get(f"{API}/ISteamUserStats/GetGlobalAchievementPercentagesForApp/v2/", {"gameid": appid})
        pct = {a["name"]: round(float(a["percent"]), 2) for a in g["achievementpercentages"]["achievements"]}
    except Exception:
        pct = {}
    # hunting list: everything left when it's 1-3, otherwise the 3 most common locked ones
    locked.sort(key=lambda a: -(pct.get(a["apiname"]) or 0))
    todo = locked if len(locked) <= 3 else locked[:3]
    need = unlocked + todo
    cached = cache.get("list", []) + cache.get("todo", [])
    icons = {a["api"]: a["icon"] for a in cached if a.get("icon")}
    descs = {a["api"]: a.get("desc", "") for a in cached}
    if any(a["apiname"] not in icons for a in need):
        try:
            s = api("ISteamUserStats/GetSchemaForGame/v2", appid=appid, l="russian")
            for a in s.get("game", {}).get("availableGameStats", {}).get("achievements", []):
                icons[a["name"]] = short_icon(a.get("icon", ""))
                descs.setdefault(a["name"], a.get("description", ""))
        except Exception:
            pass
    # unlocked ones without descriptions keep the file small; locked ones need the "how"
    items = [{
        "api": a["apiname"],
        "name": a.get("name") or a["apiname"],
        "time": a.get("unlocktime", 0),
        "icon": icons.get(a["apiname"], ""),
        "pct": pct.get(a["apiname"]),
    } for a in unlocked]
    left = [{
        "api": a["apiname"],
        "name": a.get("name") or a["apiname"],
        "desc": a.get("description") or descs.get(a["apiname"], ""),
        "icon": icons.get(a["apiname"], ""),
        "pct": pct.get(a["apiname"]),
    } for a in todo]
    return {"got": len(items), "total": len(all_ach), "list": items, "todo": left}


def short_icon(url):
    # .../steamcommunity/public/images/apps/<appid>/<hash>.jpg -> <appid>/<hash>.jpg
    i = url.find("/images/apps/")
    return url[i + len("/images/apps/"):] if i >= 0 else url


# ---------- multiplayer online (no key) ----------

ONLINE_KEEP = 120


def add_online(history, appid, day, players):
    """Append one daily sample, replacing a same-day one, and keep the last ONLINE_KEEP."""
    h = [x for x in history.get(str(appid), []) if x[0] != day]
    h.append([day, players])
    history[str(appid)] = h[-ONLINE_KEEP:]


def fetch_online(appids, day, history):
    failed = 0
    for appid in appids:
        try:
            r = get(f"{API}/ISteamUserStats/GetNumberOfCurrentPlayers/v1/", {"appid": appid}, retries=1)
            n = r.get("response", {}).get("player_count")
            if n is not None:
                add_online(history, appid, day, int(n))
        except Exception:
            failed += 1
        time.sleep(0.2)
    return failed


# ---------- news since last launch (no key) ----------

NEWS_TOP = 20
FOLLOW = {"playing", "paused", "next"}


def news_targets(games, notes):
    """Games marked in notes.json plus the most played ones that were launched at least once."""
    marked = [g for g in games if notes.get(str(g["appid"]), {}).get("status") in FOLLOW]
    top = [g for g in sorted(games, key=lambda g: -g["minutes"]) if g.get("last_played")][:NEWS_TOP]
    seen, out = set(), []
    for g in marked + top:
        if g["appid"] not in seen:
            seen.add(g["appid"])
            out.append(g)
    return out


def news_since(items, since, keep=3):
    """Official announcements (feed_type 1) newer than the last launch."""
    fresh = [n for n in items if n.get("feed_type") == 1 and n.get("date", 0) > since]
    fresh.sort(key=lambda n: -n["date"])
    return {"since": since, "count": len(fresh),
            "items": [{"title": n.get("title", ""), "url": n.get("url", ""), "date": n["date"]} for n in fresh[:keep]]}


def fetch_news(games):
    out, failed = {}, 0
    for g in games:
        try:
            r = get(f"{API}/ISteamNews/GetNewsForApp/v2/",
                    {"appid": g["appid"], "count": 10, "maxlength": 1, "feeds": "steam_community_announcements"}, retries=1)
            res = news_since(r.get("appnews", {}).get("newsitems", []), g.get("last_played") or 0)
            if res["count"]:
                out[str(g["appid"])] = res
        except Exception:
            failed += 1
        time.sleep(0.3)
    return out, failed


# ---------- friends (key) ----------

def fetch_friends(my_appids, limit=150):
    """Friends with public libraries and the games we share. Only shared appids are kept:
    the page is public, so other people's libraries and playtime stay out of it."""
    r = api("ISteamUser/GetFriendList/v1", steamid=STEAM_ID, relationship="friend")
    friends = r.get("friendslist", {}).get("friends", [])[:limit]
    since = {f["steamid"]: f.get("friend_since", 0) for f in friends}
    people = []
    ids = list(since)
    for i in range(0, len(ids), 100):
        s = api("ISteamUser/GetPlayerSummaries/v2", steamids=",".join(ids[i:i + 100]))
        people += s.get("response", {}).get("players", [])
    out = []
    for p in people:
        if p.get("communityvisibilitystate") != 3:
            continue
        try:
            g = api("IPlayerService/GetOwnedGames/v1", steamid=p["steamid"], include_played_free_games=1)
        except Exception:
            continue
        games = g.get("response", {}).get("games") or []
        common = sorted({x["appid"] for x in games} & my_appids)
        if common:
            out.append({"name": p.get("personaname", ""), "avatar": p.get("avatarmedium", ""),
                        "url": p.get("profileurl", ""), "since": since.get(p["steamid"], 0),
                        "common": common})
        time.sleep(0.3)
    out.sort(key=lambda f: -len(f["common"]))
    return out


# ---------- screenshots (key, best effort) ----------

def fetch_screenshots():
    # the key owner sees private and friends-only files too; publish only public ones
    # (visibility 0) unless SCREENSHOTS_ALL=1 is set on purpose
    show_all = os.environ.get("SCREENSHOTS_ALL") == "1"
    shots = []
    for page in range(1, 31):
        r = api("IPublishedFileService/GetUserFiles/v1", steamid=STEAM_ID, appid=0, page=page,
                numperpage=100, type="myfiles", filetype=4, return_previews=1)
        files = r.get("response", {}).get("publishedfiledetails", [])
        for f in files:
            if not show_all and f.get("visibility") != 0:
                continue
            shots.append({
                "appid": f.get("consumer_appid") or f.get("creator_appid"),
                "src": f.get("file_url") or f.get("preview_url", ""),
                "thumb": f.get("preview_url", ""),
                "time": f.get("time_created", 0),
            })
        if len(files) < 100:
            break
    return shots


# ---------- main ----------

def run():
    now = dt.datetime.now(dt.timezone.utc)
    today = now.astimezone(MSK).date().isoformat()
    day = play_day(now)
    status = {"updated": now.isoformat(timespec="seconds"), "errors": [], "has_key": bool(KEY)}

    def step(name, fn):
        try:
            log(f"- {name}")
            fn()
        except Exception as e:  # one broken source must not kill the rest
            log(f"  ! {name}: {e}")
            status["errors"].append(f"{name}: {e}")

    def do_profile():
        p = parse_profile(get(f"{COMMUNITY}/?xml=1", as_json=False))
        b = parse_badges(get(f"{COMMUNITY}/badges/", as_json=False))
        p.update(level=b["level"], xp=b["xp"], xp_to_next=b["xp_to_next"])
        save("profile.json", p)
        save("badges.json", {"updated": today, "badges": b["badges"]})

    def do_wishlist():
        r = get(f"{API}/IWishlistService/GetWishlist/v1/", {"steamid": STEAM_ID})
        items = r.get("response", {}).get("items", [])
        info = store_items([i["appid"] for i in items], prices=True)
        old = load("wishlist.json", {"items": [], "history": {}})
        hist = old.get("history", {})
        old_rel = {i["appid"]: i.get("release") for i in old.get("items", [])}
        out = []
        for i in items:
            it = info.get(i["appid"], {})
            m = meta_from_item(it) if it else {}
            price = price_from_item(it)
            h = hist.setdefault(str(i["appid"]), [])
            if price and (not h or h[-1][1] != price["final"]):
                h.append([today, price["final"], price["discount"]])
            low = min((x[1] for x in h), default=None)
            out.append({
                "appid": i["appid"],
                "name": it.get("name", str(i["appid"])),
                "added": i.get("date_added", 0),
                "priority": i.get("priority", 0),
                "capsule": asset_url(it, "main_capsule"),
                "tags": m.get("tags", []),
                "review": m.get("review"),
                "price": price,
                "low": low,
                "is_low": bool(price and low is not None and price["final"] <= low and len(h) > 1),
                "release": release_change(old_rel.get(i["appid"]), release_info(it), today) if it else None,
            })
        save("wishlist.json", {"updated": today, "country": COUNTRY, "items": out, "history": hist})

    def do_library():
        if not KEY:
            raise RuntimeError("no STEAM_API_KEY, library skipped")
        games = fetch_owned()
        lib = update_library(games, load("library.json", {}), today)
        snap = {str(g["appid"]): g["minutes"] for g in lib["games"] if g["minutes"] > 0}
        prev = latest_snapshot(today)
        daily = load("daily.json", {})
        if prev is not None:
            d = daily_delta(prev, snap)
            if d:
                daily[day] = {k: daily.get(day, {}).get(k, 0) + v for k, v in d.items()}
        save(f"snapshots/{today}.json", snap)
        prune_snapshots()
        save("daily.json", daily)

        meta = load("meta.json", {})
        # prices and reviews drift, so refresh everything weekly (and once after the format grew)
        full = weekly_day(today) or any("review" not in m for m in meta.values())
        missing = [g["appid"] for g in lib["games"] if full or str(g["appid"]) not in meta]
        if missing:
            log(f"  store meta for {len(missing)} games")
            for appid, it in store_items(missing).items():
                meta[str(appid)] = meta_from_item(it)
            for a in missing:
                meta.setdefault(str(a), {"tags": [], "review": None})
            save("meta.json", meta)
        save("library.json", lib)
        status["changed"] = [int(k) for k in daily_delta(prev or {}, snap)] if prev else []
        status["games"] = len(lib["games"])

    def do_achievements():
        if not KEY:
            raise RuntimeError("no STEAM_API_KEY, achievements skipped")
        lib = load("library.json", {"games": []})
        ach = load("achievements.json", {})
        changed = set(status.get("changed", []))
        weekly = weekly_day(today)
        todo = [g for g in lib["games"] if g["minutes"] > 0 and (
            str(g["appid"]) not in ach or g["appid"] in changed or weekly
            or (ach[str(g["appid"])].get("total") and "todo" not in ach[str(g["appid"])]))]
        todo = [g for g in todo if ach.get(str(g["appid"]), {}).get("none") is not True or weekly]
        log(f"  {len(todo)} games to check")
        failed = []
        for n, g in enumerate(todo, 1):
            key = str(g["appid"])
            try:
                res = fetch_achievements(g["appid"], ach.get(key, {}))
            except Exception:  # Steam hiccup on one game: keep old data, retry next run
                failed.append(g["name"])
                continue
            ach[key] = res if res else {"none": True}
            if n % 25 == 0:
                save("achievements.json", ach)
            time.sleep(0.3)
        save("achievements.json", ach)
        if failed:
            log(f"  skipped {len(failed)}: {', '.join(failed[:10])}")
            status["ach_skipped"] = failed

    def do_online():
        lib = load("library.json", {"games": []})
        meta = load("meta.json", {})
        ids = [g["appid"] for g in lib["games"] if g["minutes"] > 0 and meta.get(str(g["appid"]), {}).get("multi")]
        history = load("online.json", {})
        failed = fetch_online(ids, today, history)
        save("online.json", history)
        log(f"  {len(ids)} games, {failed} failed")

    def do_news():
        games = load("library.json", {"games": []})["games"]
        targets = news_targets(games, json.loads(NOTES.read_text("utf-8")) if NOTES.exists() else {})
        news, failed = fetch_news(targets)
        save("news.json", {"updated": today, "games": news})
        log(f"  {len(targets)} games, {len(news)} with news, {failed} failed")

    def do_friends():
        if not KEY:
            raise RuntimeError("no STEAM_API_KEY, friends skipped")
        if not weekly_day(today) and (DATA / "friends.json").exists():
            return
        mine = {g["appid"] for g in load("library.json", {"games": []})["games"]}
        save("friends.json", {"updated": today, "friends": fetch_friends(mine)})

    def do_screens():
        if not KEY:
            raise RuntimeError("no STEAM_API_KEY, steam screenshots skipped")
        save("screenshots.json", fetch_screenshots())

    step("profile+badges", do_profile)
    step("wishlist", do_wishlist)
    step("library", do_library)
    step("achievements", do_achievements)
    step("friends", do_friends)
    step("online", do_online)
    step("news", do_news)
    step("screenshots", do_screens)
    save("status.json", status)
    log(f"done, {len(status['errors'])} errors")
    return status


if __name__ == "__main__":
    s = run()
    # fail the Action only if the core part broke while a key is set
    sys.exit(1 if KEY and any(e.startswith("library") for e in s["errors"]) else 0)
