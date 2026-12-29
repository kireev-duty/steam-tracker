"""Daily Steam library collector.

Writes JSON files into data/ for the dashboard (index.html).
Works partially without a key (profile, level, wishlist, tags);
the library, achievements and screenshots need STEAM_API_KEY.
"""
import datetime as dt
import html
import json
import math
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
ONLY = os.environ.get("ONLY", "").strip()  # "recs": manual run from the page, suggestions only

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"  # checkout of the "data" branch, see the workflow
SERIES = ROOT / "series.json"  # hand-made list: game series in order, studio names to merge or skip
NOTES = ROOT / "notes.json"  # tier list and "not interested" marks, edited from the page
FRIENDS = ROOT / "friends.json"  # profiles to compare libraries with, edited from the page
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
    req_data = {"include_assets": True, "include_tag_count": 8, "include_basic_info": True,
                "include_supported_languages": True, "include_reviews": True, "include_release": True}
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
SINGLE = 2
RUSSIAN = 8  # elanguage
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
        "single": SINGLE in players,
        "ru": any(x.get("elanguage") == RUSSIAN and x.get("supported") for x in item.get("supported_languages") or []),
        "devs": [d["name"] for d in (item.get("basic_info") or {}).get("developers") or [] if d.get("name")],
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

ACH_V = 2  # bump to refetch every game once after the format changes


def num(x):
    try:
        return round(float(x), 2)
    except (TypeError, ValueError):
        return None


def fetch_achievements(appid):
    """Summary for achievements.json and the full list for ach/<appid>.json, or (None, None).

    IPlayerService/GetGameAchievements needs no key and has everything about the game:
    names, descriptions (hidden ones too), icons, global %, and achievement sets, which is
    how Steam splits a game's list into the base game and its DLC. The key is only needed
    to know what is unlocked and when.
    """
    schema = get(f"{API}/IPlayerService/GetGameAchievements/v1/", {"appid": appid, "language": "russian"})
    schema = schema.get("response", {})
    try:
        mine = api("ISteamUserStats/GetPlayerAchievements/v1", steamid=STEAM_ID, appid=appid, l="russian")
        mine = mine.get("playerstats", {}).get("achievements") or []
    except urllib.error.HTTPError:
        mine = []  # "no stats": nothing unlocked
    # -1: unlocked, but Steam lost the date (very old unlocks); 0 in the full list means locked
    when = {a["apiname"]: a.get("unlocktime") or -1 for a in mine if a.get("achieved")}
    rows = schema.get("achievements") or []
    if not rows:
        # delisted games may have no public schema: fall back to the player's own list
        rows = [{"internal_name": a["apiname"], "localized_name": a.get("name"),
                 "localized_desc": a.get("description", "")} for a in mine]
    if not rows:
        return None, None
    # retired achievements stop counting unless already earned, like in Steam
    rows = [a for a in rows if not a.get("archived") or a["internal_name"] in when]

    full = [[a["internal_name"], a.get("localized_name") or a["internal_name"], a.get("localized_desc") or "",
             a.get("icon") or "", a.get("icon_gray") or "", num(a.get("player_percent_unlocked")),
             when.get(a["internal_name"], 0), 1 if a.get("hidden") else 0, a.get("groupid") or 0]
            for a in rows]
    got = [r for r in full if r[0] in when]
    # hunting list: everything left when it's 1-3, otherwise the 3 most common locked ones
    locked = sorted((r for r in full if r[0] not in when), key=lambda r: -(r[5] or 0))[:3]
    icon = lambda r: f"{appid}/{r[3]}" if r[3] else ""  # noqa: E731
    out = {
        "v": ACH_V, "got": len(got), "total": len(full),
        # unlocked ones without descriptions keep the file small; locked ones need the "how"
        "list": [{"api": r[0], "name": r[1], "time": max(r[6], 0), "icon": icon(r), "pct": r[5]} for r in got],
        "todo": [{"api": r[0], "name": r[1], "desc": r[2], "icon": icon(r), "pct": r[5]} for r in locked],
    }
    sets = []
    for g in sorted(schema.get("groups") or [], key=lambda g: (g.get("order", 0), g.get("groupid", 0))):
        part = [r for r in full if r[8] == (g.get("groupid") or 0)]
        if part:
            sets.append({"id": g.get("groupid") or 0, "name": g.get("localized_name") or "",
                         "dlc": g.get("dlcappid") or 0, "got": sum(r[0] in when for r in part), "total": len(part)})
    if len(sets) > 1:
        out["sets"] = sets
    return out, {"a": full, "sets": sets}


# ---------- wishlist suggestions (no key) ----------

REC_POOL = 300   # most popular games per genre to look through
REC_KEEP = 90    # per list; the page shows 12 at a time and rerolls the rest
REC_PAGES = 3    # manual runs dig one page deeper each time, then start over
MISSED_DAYS = 730


def genre_map():
    """Steam tag name -> genre, from genres.json."""
    gs = json.loads((ROOT / "genres.json").read_text("utf-8"))["genres"]
    return {t: g for g, d in gs.items() for t in d["tags"]}, {g: d["tags"] for g, d in gs.items()}


def genre_weights(tags, by_tag):
    w = {}
    for i, t in enumerate(tags or []):
        if t in by_tag:
            w[by_tag[t]] = w.get(by_tag[t], 0) + 1 / (i + 1)
    s = sum(w.values())
    return {g: v / s for g, v in w.items()} if s else {}


def top_genres(games, meta, by_tag, n=5):
    """Genres with the most hours and, for each, the game that brought the most of them."""
    hours, best = {}, {}
    for g in games:
        for genre, w in genre_weights(meta.get(str(g["appid"]), {}).get("tags"), by_tag).items():
            m = g["minutes"] * w
            hours[genre] = hours.get(genre, 0) + m
            if m > best.get(genre, (0, None))[0]:
                best[genre] = (m, g)
    ranked = [x for x in sorted(hours, key=lambda x: -hours[x]) if hours[x] > 0][:n]
    return [(x, best[x][1]) for x in ranked]


def query_tag(tagid, start=0, count=REC_POOL):
    body = {"query": {"start": start, "count": count, "sort": 12,
                      "filters": {"released_only": True, "type_filters": {"include_games": True},
                                  "tagids_must_match": [{"tagids": [tagid]}]}},
            "context": {"language": "russian", "country_code": COUNTRY},
            "data_request": {"include_assets": True, "include_tag_count": 8, "include_reviews": True,
                             "include_release": True, "include_all_purchase_options": True}}
    r = get(f"{API}/IStoreQueryService/Query/v1/", {"input_json": json.dumps(body)})
    return r.get("response", {}).get("store_items", [])


def rec_of(it, genre, like):
    rv = (it.get("reviews") or {}).get("summary_filtered") or {}
    names = tag_names()
    players = set((it.get("categories") or {}).get("supported_player_categoryids", []))
    return {"appid": it["appid"], "name": it.get("name", str(it["appid"])),
            "capsule": asset_url(it, "main_capsule"), "review": rv.get("percent_positive"),
            "reviews": rv.get("review_count"), "released": (it.get("release") or {}).get("steam_release_date"),
            "price": price_from_item(it),
            "tags": [names.get(t["tagid"], str(t["tagid"])) for t in it.get("tags", [])][:8],
            "coop": bool(players & COOP),
            "genre": genre, "like": {"appid": like["appid"], "name": like["name"]}}


def pick_recs(cands, skip, now_ts, keep=REC_KEEP):
    """cands: (store item, genre, my best game of that genre). Two lists:
    add - proven hits (90%+, 5000+ reviews), missed - good ones out in the last two years.
    Each genre gets an equal share so one genre does not take every slot."""
    per = max(1, -(-keep // max(1, len({c[1] for c in cands}))))
    out = {"add": [], "missed": []}
    used, seen = {"add": {}, "missed": {}}, set(skip)
    good = []
    for it, genre, like in cands:
        rv = (it.get("reviews") or {}).get("summary_filtered") or {}
        pct, cnt = rv.get("percent_positive") or 0, rv.get("review_count") or 0
        if it.get("appid") and pct >= 90:
            good.append((it, genre, like, pct, cnt))
    # rating first, but a 98% with 100k reviews beats a 99% with 2k
    for it, genre, like, pct, cnt in sorted(good, key=lambda x: -(x[3] + 2 * math.log10(max(x[4], 1)))):
        a = it["appid"]
        if a in seen:
            continue
        rel = (it.get("release") or {}).get("steam_release_date") or 0
        kind = "missed" if rel and now_ts - rel < MISSED_DAYS * 86400 and cnt >= 1000 else "add" if cnt >= 5000 else None
        if not kind or len(out[kind]) >= keep or used[kind].get(genre, 0) >= per:
            continue
        used[kind][genre] = used[kind].get(genre, 0) + 1
        out[kind].append(rec_of(it, genre, like))
        seen.add(a)
    return out


# ---------- series and studios (no key) ----------

STUDIO_KEEP = 20
STUDIO_GAMES = 12  # unowned games shown per studio
TIER_WEIGHT = {"S": 3, "A": 2, "B": 1.3, "C": 0.6, "D": 0.2}
SEARCH = "https://store.steampowered.com/search/results/"


def studio_name(dev, cfg):
    """Merged studio name, or None for porters listed next to the real developer."""
    if re.search(cfg.get("skip") or "$^", dev, re.I):
        return None
    return cfg.get("alias", {}).get(dev, dev)


def top_studios(games, meta, notes, cfg, keep=STUDIO_KEEP):
    """Favourite studios. Hours count as a square root and stop at 200 per game,
    so one endless online game does not outrank five finished ones."""
    st = {}
    for g in games:
        if not g["minutes"]:
            continue
        devs = meta.get(str(g["appid"]), {}).get("devs") or []
        w = TIER_WEIGHT.get(notes.get(str(g["appid"]), {}).get("tier"), 1)
        for name in {studio_name(d, cfg) for d in devs} - {None}:
            s = st.setdefault(name, {"name": name, "score": 0, "devs": set()})
            s["score"] += math.sqrt(min(g["minutes"] / 60, 200)) * w
            s["devs"] |= {d for d in devs if studio_name(d, cfg) == name}
    top = sorted(st.values(), key=lambda s: (-s["score"], s["name"]))[:keep]
    return [{"name": s["name"], "score": round(s["score"], 1), "devs": sorted(s["devs"])} for s in top]


def dev_appids(dev):
    """Games (no DLC or soundtracks) the store lists for a developer, newest first."""
    r = get(SEARCH, {"query": "", "start": 0, "count": 50, "infinite": 1, "cc": COUNTRY.lower(),
                     "category1": 998, "sort_by": "Released_DESC", "developer": dev})
    return [int(a) for a in re.findall(r'data-ds-appid="(\d+)"', r.get("results_html", ""))]


def info_from_item(it):
    m = meta_from_item(it)
    return {"name": it.get("name", ""), "price": price_from_item(it), "release": release_info(it),
            **{k: m[k] for k in ("capsule", "review", "reviews", "is_free")}}


def pick_studio_games(ids, info, skip, keep=STUDIO_GAMES):
    """Unowned games worth showing: announced ones, then released with 500+ reviews, newest first."""
    out = []
    for a in dict.fromkeys(ids):
        x = info.get(a)
        if not x or a in skip:
            continue
        if x["release"]["soon"] or (x["reviews"] or 0) >= 500:
            out.append(a)
    out.sort(key=lambda a: (not info[a]["release"]["soon"], -(info[a]["release"]["date"] or 0)))
    return out[:keep]


# ---------- friends: shared games (key) ----------

def friend_id(q):
    """SteamID64, a profile link or a custom URL name -> SteamID64."""
    q = q.strip().rstrip("/")
    m = re.search(r"(?:profiles/)?(7656\d{13})$", q)
    if m:
        return m.group(1)
    vanity = re.sub(r"^.*/id/", "", q)
    r = api("ISteamUser/ResolveVanityURL/v1", vanityurl=vanity).get("response", {})
    if r.get("success") != 1:
        raise RuntimeError(f"no such profile: {vanity}")
    return r["steamid"]


def fetch_friends(entries):
    """Each friend's public library. Games only show up if their 'Game details' privacy is Public."""
    out = []
    for q in entries:
        try:
            sid = friend_id(q)
        except Exception as e:
            out.append({"q": q, "error": str(e)})
            continue
        who = (api("ISteamUser/GetPlayerSummaries/v2", steamids=sid).get("response", {}).get("players") or [{}])[0]
        r = api("IPlayerService/GetOwnedGames/v1", steamid=sid, include_appinfo=1, include_played_free_games=1)
        games = r.get("response", {}).get("games")
        out.append({"q": q, "steamid": sid, "name": who.get("personaname", sid), "avatar": who.get("avatarfull", ""),
                    "private": games is None,
                    "games": sorted(([g["appid"], g.get("playtime_forever", 0), g.get("name", "")] for g in games or []),
                                    key=lambda x: -x[1])})
        time.sleep(0.3)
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
        full = weekly_day(today) or any("devs" not in m for m in meta.values())
        missing = [g["appid"] for g in lib["games"] if full or str(g["appid"]) not in meta]
        if missing:
            log(f"  store meta for {len(missing)} games")
            for appid, it in store_items(missing).items():
                meta[str(appid)] = meta_from_item(it)
            for a in missing:  # not in the store: keep the keys so it is not refetched daily
                m = meta.setdefault(str(a), {})
                for k, v in (("tags", []), ("review", None), ("devs", [])):
                    m.setdefault(k, v)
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

        def due(g):
            a = ach.get(str(g["appid"]))
            if a is None or weekly:
                return True
            if a.get("none"):
                return a.get("v") != ACH_V
            # old format or the full list went missing
            return g["appid"] in changed or a.get("v") != ACH_V or not (DATA / f"ach/{g['appid']}.json").exists()

        # unplayed games too: their lists show up in search, and old games can have
        # unlocks with no playtime recorded
        todo = [g for g in lib["games"] if due(g)]
        log(f"  {len(todo)} games to check")
        failed = []
        for n, g in enumerate(todo, 1):
            key = str(g["appid"])
            try:
                res, full = fetch_achievements(g["appid"])
            except Exception:  # Steam hiccup on one game: keep old data, retry next run
                failed.append(g["name"])
                continue
            ach[key] = res if res else {"none": True, "v": ACH_V}
            if full:
                save(f"ach/{key}.json", full)
            if n % 25 == 0:
                save("achievements.json", ach)
            time.sleep(0.3)
        save("achievements.json", ach)
        if failed:
            log(f"  skipped {len(failed)}: {', '.join(failed[:10])}")
            status["ach_skipped"] = failed

    def do_recs():
        prev = load("recs.json", None)
        if not ONLY and not weekly_day(today) and prev:
            return
        # weekly run starts from the top; each manual one goes a page deeper for new names
        page = (prev.get("page", 0) + 1) % REC_PAGES if ONLY and prev else 0
        games = load("library.json", {"games": []})["games"]
        if not games:
            raise RuntimeError("no library yet, suggestions skipped")
        meta = load("meta.json", {})
        by_tag, tags_of = genre_map()
        ids = {n: i for i, n in tag_names().items()}
        cands = []
        for genre, like in top_genres(games, meta, by_tag):
            tid = next((ids[t] for t in tags_of[genre] if t in ids), None)
            if tid is None:
                continue
            cands += [(it, genre, like) for it in query_tag(tid, page * REC_POOL)]
            time.sleep(0.5)
        skip = {g["appid"] for g in games} | {i["appid"] for i in load("wishlist.json", {"items": []})["items"]}
        notes = json.loads(NOTES.read_text("utf-8")) if NOTES.exists() else {}
        skip |= {int(k) for k, v in notes.items() if v.get("nope")}
        recs = pick_recs(cands, skip, now.timestamp())
        save("recs.json", {"updated": today, "at": now.isoformat(timespec="seconds"), "page": page, **recs})
        log(f"  {len(recs['add'])} to add, {len(recs['missed'])} missed")

    def do_series():
        cfg = json.loads(SERIES.read_text("utf-8"))
        prev = load("studios.json", None)
        games = load("library.json", {"games": []})["games"]
        if not games:
            raise RuntimeError("no library yet, series skipped")
        owned = {g["appid"] for g in games}
        wanted = {a for s in cfg["series"] for x in s["games"] for a in x["ids"]} - owned
        if prev and not ONLY and not weekly_day(today) and wanted <= set(prev["asked"]):
            return
        notes = json.loads(NOTES.read_text("utf-8")) if NOTES.exists() else {}
        found = {}
        studios = top_studios(games, load("meta.json", {}), notes, cfg["studios"])
        for s in studios:
            for d in s["devs"]:
                try:
                    found.setdefault(s["name"], []).extend(dev_appids(d))
                except Exception as e:  # keep last week's list for this studio
                    log(f"  ! {d}: {e}")
                    old = next((x["games"] for x in (prev or {}).get("studios", []) if x["name"] == s["name"]), [])
                    found.setdefault(s["name"], []).extend(old)
                time.sleep(2)  # the store search answers 429 when asked faster
        ids = (wanted | {a for v in found.values() for a in v}) - owned
        info = {a: info_from_item(it) for a, it in store_items(sorted(ids)).items() if it.get("name")}
        editions = {a for s in cfg["series"] for x in s["games"] if owned & set(x["ids"]) for a in x["ids"]}
        for s in studios:
            s["games"] = pick_studio_games(found.get(s["name"], []), info, owned | editions)
        used = wanted | {a for s in studios for a in s["games"]}
        save("studios.json", {"updated": today, "asked": sorted(wanted), "studios": studios,
                              "info": {str(a): info[a] for a in sorted(used) if a in info}})
        log(f"  {len(studios)} studios, {len(used & set(info))} unowned games")

    def do_friends():
        entries = json.loads(FRIENDS.read_text("utf-8")) if FRIENDS.exists() else []
        if not entries:
            save("friends.json", {"at": now.isoformat(timespec="seconds"), "friends": []})
            return
        if not KEY:
            raise RuntimeError("no STEAM_API_KEY, friends skipped")
        fr = fetch_friends(entries)
        save("friends.json", {"at": now.isoformat(timespec="seconds"), "friends": fr})
        log(f"  {len(fr)} friends, {sum(1 for f in fr if f.get('private') or f.get('error'))} hidden")

    def do_screens():
        if not KEY:
            raise RuntimeError("no STEAM_API_KEY, steam screenshots skipped")
        save("screenshots.json", fetch_screenshots())

    parts = {"recs": do_recs, "friends": do_friends, "series": do_series}
    if ONLY in parts:
        step(ONLY, parts[ONLY])
        log(f"done, {len(status['errors'])} errors")
        return status
    step("profile+badges", do_profile)
    step("wishlist", do_wishlist)
    step("library", do_library)
    step("achievements", do_achievements)
    step("suggestions", do_recs)
    step("series+studios", do_series)
    step("friends", do_friends)
    step("screenshots", do_screens)
    # files of removed sections: multiplayer pulse, news
    for old in ("online.json", "news.json"):
        (DATA / old).unlink(missing_ok=True)
    save("status.json", status)
    log(f"done, {len(status['errors'])} errors")
    return status


if __name__ == "__main__":
    s = run()
    # fail the Action only if the core part broke while a key is set
    sys.exit(1 if KEY and any(e.startswith("library") for e in s["errors"]) else 0)
