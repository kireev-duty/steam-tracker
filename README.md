# steam-tracker

A personal Steam library tracker that updates itself once a day and renders a dashboard on GitHub Pages, split into tabs: Overview, Library, Achievements, Wishlist, Tier list, Year.

- **Overview** — total hours, a few headline numbers and the most played games
- **Activity** — a year heatmap and monthly totals, built from daily playtime snapshots
- **Library** — search, sort and filter (never launched, under 2 hours, by status), achievement progress per game; the status is set right in the row
- **Achievements** — rarest unlocked (global %), latest unlocks, games close to 100%
- **Tier list** — S/A/B/C/D rows you fill yourself: drag covers with a mouse, or tap a game and then a row on a phone
- **Badges** — every earned badge with level, XP and unlock date
- **Screenshots** — public profile screenshots plus local ones added with `add_screens.py`
- **Wishlist** — current US prices and discounts, price history and "best price seen" flags
- **Library value** — what the shelf costs at today's US prices, and how much of it was never launched
- **Genres, streaks and records** (Year tab) — hours split across ~30 genres (Steam tags mapped in `genres.json`, earlier tags weigh more) with a title for the lead one, play streaks, first achievement, busiest days
- **Year in review** — achievements by month, top games of the year and a daily share card (`data/card.png`, also the link preview)
- **Refund window** — new games still inside Steam's refund rule (14 days, under 2 hours), with days left
- **Statuses and journal** — playing / next / done / paused / dropped, a rating and a note per game, kept in `notes.json` and edited from the page
- **Release radar** — wishlist games coming out within 90 days, plus "released" and "delayed" flags caught night by night
- **What to add** (Wishlist tab) — recently wishlisted games, proven hits in your top genres you don't own (90%+, 5000+ reviews) and good ones from the last two years you missed, each with the game of yours it resembles; plus "buy first" picks from the wishlist

## How it works

`collect.py` runs in GitHub Actions every day at 00:00 UTC and pulls data from the Steam Web API and the public profile into `data/`. That folder is a checkout of the `data` branch, which always holds a single commit (amended and force-pushed each night), so `main` keeps only code. The same workflow then deploys `index.html`, `notes.json`, `data/` and `screens/` to Pages. A push to `main` only redeploys. There is no build step and no server.

| Data | Source | Needs API key |
| --- | --- | --- |
| Owned games, playtime | `IPlayerService/GetOwnedGames` | yes |
| Achievements | `ISteamUserStats/GetPlayerAchievements`, `GetSchemaForGame`, `GetGlobalAchievementPercentagesForApp` | yes |
| Screenshots | `IPublishedFileService/GetUserFiles` | yes |
| Profile, level, badges | public profile XML and badges page | no |
| Wishlist and prices | `IWishlistService/GetWishlist`, `IStoreBrowseService/GetItems` | no |
| Tags, art, prices, reviews, co-op | `IStoreBrowseService/GetItems`, `IStoreService/GetTagList` | no |
| Suggestions (weekly) | `IStoreQueryService/Query` by the tags of your top five genres | no |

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

## Game statuses

Press **Войти** in the page header and paste a fine-grained GitHub token (Repository access: only `steam-tracker`; Permissions: Contents read and write). It stays in that browser's local storage. After that, every row in Library gets a status picker and the Tier list becomes editable; changes are batched for a couple of seconds and committed to `notes.json` in `main`, which redeploys the page. Without the token the page is read-only for everyone.

The file can still be edited by hand:

```json
{
  "730":    {"status": "playing", "note": "premier with friends"},
  "1245620": {"status": "done", "done": "2026-11-20", "rating": 9, "note": "best boss fights"},
  "292030": {"status": "next"}
}
```

`status` is one of `playing`, `next`, `done`, `paused`, `dropped`. A finished game gets a date field in its Library row; games with a `done` date show up in that year's review. `tier` is `S`..`D` with `tier_pos` for the order inside a row, and putting a game into a tier marks it `done`.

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
