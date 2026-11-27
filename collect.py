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
DATA = ROOT / "data"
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


def store_items(appids, prices=False):
    """Batch IStoreBrowseService/GetItems: names, tags, capsules and (optionally) prices."""
    out = {}
    req_data = {"include_assets": True, "include_tag_count": 8, "include_basic_info": False}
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


def meta_from_item(item):
    names = tag_names()
    return {
        "tags": [names.get(t["tagid"], str(t["tagid"])) for t in item.get("tags", [])][:8],
        "capsule": asset_url(item, "main_capsule"),
        "portrait": asset_url(item, "library_capsule"),
        "is_free": bool(item.get("is_free")),
        "released": (item.get("release") or {}).get("steam_release_date"),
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


def latest_snapshot(before):
    snaps = sorted((DATA / "snapshots").glob("*.json"))
    snaps = [p for p in snaps if p.stem < before]
    return json.loads(snaps[-1].read_text("utf-8")) if snaps else None


# ---------- achievements (key) ----------

def fetch_achievements(appid, cache):
    try:
        mine = api("ISteamUserStats/GetPlayerAchievements/v1", steamid=STEAM_ID, appid=appid, l="russian")
    except urllib.error.HTTPError:
        return None  # no stats for this game
    ps = mine.get("playerstats", {})
    if not ps.get("success") or not ps.get("achievements"):
        return None
    unlocked = [a for a in ps["achievements"] if a.get("achieved")]
    if not unlocked:
        return {"got": 0, "total": len(ps["achievements"]), "list": []}
    icons = {a["api"]: a["icon"] for a in cache.get("list", []) if a.get("icon")}
    if any(a["apiname"] not in icons for a in unlocked):
        try:
            s = api("ISteamUserStats/GetSchemaForGame/v2", appid=appid, l="russian")
            for a in s.get("game", {}).get("availableGameStats", {}).get("achievements", []):
                icons[a["name"]] = short_icon(a.get("icon", ""))
        except Exception:
            pass
    try:
        g = get(f"{API}/ISteamUserStats/GetGlobalAchievementPercentagesForApp/v2/", {"gameid": appid})
        pct = {a["name"]: round(float(a["percent"]), 2) for a in g["achievementpercentages"]["achievements"]}
    except Exception:
        pct = {}
    # only unlocked ones are stored: the page never shows locked achievements and this keeps the file small
    items = [{
        "api": a["apiname"],
        "name": a.get("name") or a["apiname"],
        "time": a.get("unlocktime", 0),
        "icon": icons.get(a["apiname"], ""),
        "pct": pct.get(a["apiname"]),
    } for a in unlocked]
    return {"got": len(items), "total": len(ps["achievements"]), "list": items}


def short_icon(url):
    # .../steamcommunity/public/images/apps/<appid>/<hash>.jpg -> <appid>/<hash>.jpg
    i = url.find("/images/apps/")
    return url[i + len("/images/apps/"):] if i >= 0 else url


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
                "id": f.get("publishedfileid"),
                "appid": f.get("consumer_appid") or f.get("creator_appid"),
                "src": f.get("file_url") or f.get("preview_url", ""),
                "thumb": f.get("preview_url", ""),
                "title": f.get("title", ""),
                "time": f.get("time_created", 0),
                "source": "steam",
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
        out = []
        for i in items:
            it = info.get(i["appid"], {})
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
                "tags": meta_from_item(it)["tags"] if it else [],
                "price": price,
                "low": low,
                "is_low": bool(price and low is not None and price["final"] <= low and len(h) > 1),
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
        save("daily.json", daily)

        meta = load("meta.json", {})
        missing = [g["appid"] for g in lib["games"] if str(g["appid"]) not in meta]
        if missing:
            log(f"  store meta for {len(missing)} games")
            for appid, it in store_items(missing).items():
                meta[str(appid)] = meta_from_item(it)
            for a in missing:
                meta.setdefault(str(a), {"tags": []})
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
        weekly = dt.date.fromisoformat(today).weekday() == 0
        todo = [g for g in lib["games"] if g["minutes"] > 0 and (
            str(g["appid"]) not in ach or g["appid"] in changed or weekly)]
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

    def do_screens():
        if not KEY:
            raise RuntimeError("no STEAM_API_KEY, steam screenshots skipped")
        save("screenshots.json", fetch_screenshots())

    step("profile+badges", do_profile)
    step("wishlist", do_wishlist)
    step("library", do_library)
    step("achievements", do_achievements)
    step("screenshots", do_screens)
    save("status.json", status)
    log(f"done, {len(status['errors'])} errors")
    return status


if __name__ == "__main__":
    s = run()
    # fail the Action only if the core part broke while a key is set
    sys.exit(1 if KEY and any(e.startswith("library") for e in s["errors"]) else 0)
