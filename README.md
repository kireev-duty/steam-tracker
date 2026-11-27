# steam-tracker

A personal Steam library tracker that updates itself once a day and renders a single-page dashboard on GitHub Pages.

- **Shelf** — a treemap of the most played games, sized by hours
- **Activity** — a year heatmap and monthly totals, built from daily playtime snapshots
- **Library** — search, sort and filter (never launched, under 2 hours), achievement progress per game
- **Achievements** — rarest unlocked (global %), latest unlocks, games close to 100%
- **Badges** — every earned badge with level, XP and unlock date
- **Screenshots** — public profile screenshots plus local ones added with `add_screens.py`
- **Wishlist** — current US prices and discounts, price history and "best price seen" flags
- **Library value** — what the shelf costs at today's US prices, and how much of it was never launched
- **Genre DNA, streaks and records** — hours by genre with a title for the lead one, play streaks, first achievement, busiest days
- **Hunt for 100%** — games one to three achievements away from perfect, plus the most common ones still locked
- **Friends** — friends with public libraries, shared games and co-op games to play together (only shared appids are stored)
- **Year in review** — achievements by month, top games of the year and a daily share card (`data/card.png`, also the link preview)
- **What to play** — a spin wheel of 12 backlog games, well reviewed ones first, plus "buy first" picks from the wishlist matched to your genres

## How it works

`collect.py` runs in GitHub Actions every day at 00:00 UTC, pulls data from the Steam Web API and the public profile, and commits JSON files to `data/`. `index.html` reads those files; there is no build step and no server.

| Data | Source | Needs API key |
| --- | --- | --- |
| Owned games, playtime | `IPlayerService/GetOwnedGames` | yes |
| Achievements | `ISteamUserStats/GetPlayerAchievements`, `GetSchemaForGame`, `GetGlobalAchievementPercentagesForApp` | yes |
| Screenshots | `IPublishedFileService/GetUserFiles` | yes |
| Profile, level, badges | public profile XML and badges page | no |
| Wishlist and prices | `IWishlistService/GetWishlist`, `IStoreBrowseService/GetItems` | no |
| Tags, art, prices, reviews, co-op | `IStoreBrowseService/GetItems`, `IStoreService/GetTagList` | no |
| Friends | `ISteamUser/GetFriendList`, `GetPlayerSummaries`, `IPlayerService/GetOwnedGames` | yes |

Playtime history starts on the first run: Steam only reports lifetime totals, so the heatmap fills up day by day.

## Setup

1. Get a Steam Web API key at <https://steamcommunity.com/dev/apikey>.
2. In Steam, set **Privacy → Game details** to *Public* (and keep the wishlist public).
3. Add the key as a repository secret named `STEAM_API_KEY`:
   ```
   gh secret set STEAM_API_KEY
   ```
4. Enable GitHub Pages: *Settings → Pages → Deploy from branch → main / root*.
5. Run the workflow once: *Actions → collect → Run workflow*.

To track another account, set `STEAM_ID` and `STEAM_VANITY` env variables in the workflow. Price region is `STEAM_COUNTRY` (default `US`).

## Local screenshots

Steam keeps screenshots in `Steam/userdata/<account>/760/remote/<appid>/screenshots`. This copies new ones into `screens/` as compressed WebP and updates `data/screens_local.json`:

```
pip install -r requirements.txt
python add_screens.py                 # everything new
python add_screens.py --appid 730     # one game
python add_screens.py --from D:\pics --appid 730
```

Then commit and push `screens/` and `data/`.

## Run locally

```
python collect.py                     # works without a key, partially
python -m http.server 8000            # open http://localhost:8000
python tests/check_collect.py         # offline tests
```

Fonts: Unbounded and Onest (SIL Open Font License, see `fonts/`). Not affiliated with Valve. Game art belongs to its owners.
