# steam-tracker

A personal Steam library tracker that updates itself once a day and renders a dashboard on GitHub Pages, split into tabs: Overview, Library, Achievements, Series, Wishlist, Tier list, Year, Screenshots.

- **Overview** — total hours, a few headline numbers and the most played games
- **Activity** — a year heatmap and monthly totals, built from daily playtime snapshots
- **Rhythm** (Overview tab) — when you play, read from every achievement unlock since the first one: hours of the day, weekdays, achievements and newly started games per year, with a verdict (night owl, evening player…). Unlocks count as play-hours, one per game per clock hour, so bulk unlocks don't skew it
- **Library** — search, sort and filters (never launched, under 2 hours, genre, achievements in progress / 100% / none, co-op; remembered between visits), achievement progress per game
- **What to play tonight** (Library tab) — a random game from the shelf under the current filters, leaning toward barely played, well reviewed and your genres; one click starts it in Steam
- **Friends** (Library tab) — add a friend by profile link or SteamID: games you both own with co-op or multiplayer, what they play most that you don't have, and your favourites they don't own. Only public libraries show up
- **Achievements** — every game with achievements, searchable and filterable (in progress, 100%, none yet, with DLC sets). A game opens its full list: unlocked and locked with how to get them, hidden ones behind a spoiler, global %, unlock dates, split into the base game and DLC where the developer uses Steam achievement sets. Below: total unlocked and average completion, how rare your unlocks are (<1% … 50%+), the hardest 100% games, completion by genre, rarest unlocked, latest unlocks, games close to 100%
- **Missed hits** (Series tab) — owned single-player games with 85%+ and 10,000+ reviews played for less than two hours, closest to your genres first. Another edition you already played hides the game; logged in, you can mark one as played outside Steam or not interesting
- **Series** (Series tab) — ~70 series from `series.json` in play order: what is played, waiting on the shelf or missing (with price), and which part to play next
- **Studios** (Series tab) — top 20 studios by hours and tier list, with their announced games and releases you don't own
- **Tier list** — S/A/B/C/D rows you fill yourself: tap a game and pick S–D, or drag covers with a mouse
- **Screenshots** (own tab) — public profile screenshots plus local ones added with `add_screens.py`
- **Wishlist** — current US prices and discounts, price history and "best price seen" flags
- **Library value** — what the shelf costs at today's US prices, and how much of it was never launched
- **Genres, streaks and records** (Year tab) — hours split across ~30 genres (Steam tags mapped in `genres.json`, earlier tags weigh more) with a title for the lead one, play streaks, first achievement, busiest days
- **Year in review** — achievements by month, top games of the year and a daily share card (`data/card.png`) used as the link preview
- **Refund window** — new games still inside Steam's refund rule (14 days, under 2 hours), with days left
- **Release radar** — wishlist games coming out within 90 days, plus "released" and "delayed" flags caught night by night
- **What to add** (Wishlist tab) — recently wishlisted games, proven hits in your top genres you don't own (90%+, 5000+ reviews) and good ones from the last two years you missed, each with the game of yours it resembles; plus "buy first" picks from the wishlist. The collector keeps ~90 per list, the page shows 12 and **Обновить** walks through the rest; filters by genre, price, year, rating and co-op. Logged in, you can hide a game for good and rebuild the pool from Steam (one page deeper each time)

## How it works

`collect.py` runs in GitHub Actions every day at 00:00 UTC and pulls data from the Steam Web API and the public profile into `data/`. That folder is a checkout of the `data` branch, which always holds a single commit (amended and force-pushed each night), so `main` keeps only code. The same workflow then deploys `index.html`, `notes.json`, `genres.json`, `series.json`, `data/` and `screens/` to Pages. A push to `main` only redeploys. There is no build step and no server.

| Data | Source | Needs API key |
| --- | --- | --- |
| Owned games, playtime | `IPlayerService/GetOwnedGames` | yes |
| Achievements: what is unlocked and when | `ISteamUserStats/GetPlayerAchievements` | yes |
| Achievements: names, descriptions, icons, global %, sets (base game / DLC) | `IPlayerService/GetGameAchievements` | no |
| Screenshots | `IPublishedFileService/GetUserFiles` | yes |
| Profile, level, XP | public profile XML and badges page | no |
| Wishlist and prices | `IWishlistService/GetWishlist`, `IStoreBrowseService/GetItems` | no |
| Tags, art, prices, reviews, co-op | `IStoreBrowseService/GetItems`, `IStoreService/GetTagList` | no |
| Suggestions (weekly or on demand) | `IStoreQueryService/Query` by the tags of your top five genres | no |
| Series and studios (weekly or when `series.json` gets new games) | store search by developer, `IStoreBrowseService/GetItems` | no |
| Friends' libraries | `ISteamUser/ResolveVanityURL`, `ISteamUser/GetPlayerSummaries`, `IPlayerService/GetOwnedGames` | yes |

Achievements live in two places: `data/achievements.json` (counts, unlocked list, next three to hunt) for the dashboard, and `data/ach/<appid>.json` with the full list, loaded when a game is opened. DLC achievements show up separately only if the developer set up achievement sets in Steamworks; otherwise Steam keeps them in one list and there is no way to tell them apart.

The refund window uses the day a game first showed up in the library, so it only works for games bought after the tracker started.

Playtime history starts on the first run: Steam only reports lifetime totals, so the heatmap fills up day by day.

## Setup

1. Get a Steam Web API key at <https://steamcommunity.com/dev/apikey>.
2. In Steam, set **Privacy → Game details** to *Public* (and keep the wishlist public).
3. Add the key as a repository secret named `STEAM_API_KEY`:
   ```
   gh secret set STEAM_API_KEY
   ```
4. Create the `data` branch once: `git switch --orphan data && git commit --allow-empty -m data && git push -u origin data && git switch main`.
5. Enable GitHub Pages: *Settings → Pages → Source → GitHub Actions*.
6. Run the workflow once: *Actions → collect → Run workflow*.

To track another account, set `STEAM_ID` and `STEAM_VANITY` env variables in the workflow. Price region is `STEAM_COUNTRY` (default `US`).

## Editing the tier list

Press **Войти** in the page header and paste a fine-grained GitHub token (Repository access: only `steam-tracker`; Permissions: Contents read and write, plus Actions read and write for the "rebuild" button and friends — they start the workflow with `only: recs` or `only: friends`). It stays in that browser's local storage. After that the Tier list becomes editable; changes are batched for a couple of seconds and committed to `notes.json` in `main`, which redeploys the page. Without the token the page is read-only for everyone.

The file can still be edited by hand:

```json
{
  "292030": {"tier": "S", "tier_pos": 0},
  "1245620": {"tier": "S", "tier_pos": 1},
  "730": {"tier": "B", "tier_pos": 0}
}
```

`tier` is `S`..`D`, `tier_pos` is the order inside a row, `nope: 1` hides a game from suggestions and missed hits, `done: 1` counts it as played outside Steam.

## Editing series

`series.json` lists series in play order. `ids` holds every edition of the same game, the one worth buying first; hours in any of them count. Steam's own franchise tags cover only half of the library, so the list is kept by hand. `studios.skip` drops porters credited as developers, `studios.alias` merges one studio listed under several names.

Friends live in `friends.json` as a plain list of profile links, SteamIDs or custom URL names; the page edits it the same way.

## Local screenshots

Steam keeps screenshots in `Steam/userdata/<account>/760/remote/<appid>/screenshots`. This copies new ones into `screens/` as compressed WebP and updates `screens/local.json`:

```
pip install -r requirements.txt
python add_screens.py                 # everything new
python add_screens.py --appid 730     # one game
python add_screens.py --from D:\pics --appid 730
```

Then commit and push `screens/`.

## Run locally

```
git worktree add data data            # or: git clone -b data <repo> data
python collect.py                     # works without a key, partially
python -m http.server 8000            # open http://localhost:8000
python tests/check_collect.py         # offline tests
```

Fonts: Unbounded and Onest (SIL Open Font License, see `fonts/`). Not affiliated with Valve. Game art belongs to its owners.
