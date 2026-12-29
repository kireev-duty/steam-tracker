# steam-tracker

A personal Steam library tracker that updates itself once a day and renders a dashboard on GitHub Pages.

- **Обзор** (Overview): total hours, the most played games on a shelf sized by playtime, a few headline numbers, what to play tonight and what to buy first. New games still inside the Steam refund window (14 days, under 2 hours) show up here too, counted from the day the tracker first saw them
- **Игры** (Games)
  - *Library*: search, sortable table, filters by playtime, genre, achievements and co-op (remembered between visits), and a random pick from the current filters, leaning toward barely played, well reviewed and your genres
  - *Tier list*: S/A/B/C/D rows you fill yourself, by tapping a game or dragging it
  - *Series*: about 70 series from `series.json` in play order, with what is played, waiting on the shelf or missing (with price), and the part to play next
  - *Missed hits*: owned single-player games with 85%+ and 10,000+ reviews, played for less than two hours. Another edition you already played hides the game
  - *Studios*: top 20 studios by hours and tier list, each with its whole catalogue: your games with hours first, then everything you don't own
  - *Friends*: games you both own, what they play most that you don't have, and your favourites they don't own. The tab shows up once there are friends or the owner is logged in; only public libraries are visible
- **Ачивки** (Achievements): every game with its completion. *Search* looks through every achievement of every game by name and description. A game opens its full list with descriptions, global %, unlock dates and DLC sets, hidden ones behind a spoiler. The summary has the rarest and latest unlocks, how rare they are overall, the hardest 100% games and completion by genre
- **Вишлист** (Wishlist): current US prices and discounts, a "lowest seen" mark, recent and upcoming releases. *What to add* suggests proven hits and good recent games in your top genres; **Обновить** walks through a pool of about 90 per list, filters work by genre, price, year, rating and co-op
- **Статистика** (Stats): when you play, read from achievement unlock times (hours of the day, weekdays, years); records; hours by genre (Steam tags mapped in `genres.json`); year in review with a daily heatmap
- **Скриншоты** (Screenshots): public profile screenshots plus local ones added with `add_screens.py`

## How it works

`collect.py` runs in GitHub Actions every day at 00:00 UTC and pulls data from the Steam Web API and the public profile into `data/`. That folder is a checkout of the `data` branch, which always holds a single commit (amended and force-pushed each night), so `main` keeps only code. The same workflow then deploys the page, the hand-kept JSON files, `data/` and `screens/` to Pages. A push to `main` only redeploys. There is no bundler and no server: the page is plain HTML, CSS and ES modules. On deploy `js/` and `style.css` go into a folder named after the commit, so a browser never mixes cached modules from two versions.

```
index.html        page shell and dialogs
style.css
js/main.js        tabs and hash routes
js/data.js        loading, genres, scores
js/util.js        formatting, covers, lists, charts
js/github.js      login, commits to notes.json and friends.json
js/views/*.js     one file per screen
collect.py        nightly collector
card.py           link preview image
```

| Data | Source | Needs API key |
| --- | --- | --- |
| Owned games, playtime | `IPlayerService/GetOwnedGames` | yes |
| Achievements: what is unlocked and when | `ISteamUserStats/GetPlayerAchievements` | yes |
| Achievements: names, descriptions, icons, global %, sets (base game / DLC) | `IPlayerService/GetGameAchievements` | no |
| Screenshots | `IPublishedFileService/GetUserFiles` | yes |
| Profile, level | public profile XML and badges page | no |
| Wishlist and prices | `IWishlistService/GetWishlist`, `IStoreBrowseService/GetItems` | no |
| Tags, art, prices, reviews, co-op | `IStoreBrowseService/GetItems`, `IStoreService/GetTagList` | no |
| Suggestions (weekly or on demand) | `IStoreQueryService/Query` by the tags of your top five genres | no |
| Series and studios (weekly or when `series.json` gets new games) | store search by developer, `IStoreBrowseService/GetItems` | no |
| Friends' libraries | `ISteamUser/ResolveVanityURL`, `ISteamUser/GetPlayerSummaries`, `IPlayerService/GetOwnedGames` | yes |

Achievements live in two places: `data/achievements.json` (counts, unlocked list, next three to hunt) for the dashboard, and `data/ach/<appid>.json` with the full list, loaded when a game is opened. DLC achievements show up separately only if the developer set up achievement sets in Steamworks; otherwise Steam keeps them in one list and there is no way to tell them apart.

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
python collect.py search              # index for the achievement search
python -m http.server 8000            # open http://localhost:8000
python tests/check_collect.py         # offline tests
```

Fonts: Unbounded and Onest (SIL Open Font License, see `fonts/`). Not affiliated with Valve. Game art belongs to its owners.
