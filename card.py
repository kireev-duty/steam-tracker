"""Draws data/card.png (1200x630): a share card and the og:image of the page."""
import io
import json
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
W, H = 1200, 630
INK, SHELF, PAPER, DIM, AMBER, TEAL = "#1d1a2b", "#272338", "#ece6d6", "#a59fb6", "#ffb347", "#5ec8b8"
DNA_COLORS = ["#ffb347", "#5ec8b8", "#ff7a90", "#9d8cff", "#e6d36a", "#7fb4ff", "#5a536e"]

# Steam tag -> genre, shared with the page
GENRE = {t: g for g, d in json.loads((ROOT / "genres.json").read_text(encoding="utf-8"))["genres"].items() for t in d["tags"]}


def font(name, size, weight):
    f = ImageFont.truetype(str(ROOT / "fonts" / name), size)
    f.set_variation_by_axes([weight])
    return f


def genres_of(meta):
    """Genres of one game, weights sum to 1; earlier Steam tags weigh more."""
    w = {}
    for i, t in enumerate(meta.get("tags") or []):
        if t in GENRE:
            w[GENRE[t]] = w.get(GENRE[t], 0) + 1 / (i + 1)
    s = sum(w.values())
    return {g: v / s for g, v in w.items()}


def dna(games, meta, top=6):
    hours = {}
    for g in games:
        if g["minutes"]:
            for t, w in genres_of(meta.get(str(g["appid"]), {})).items():
                hours[t] = hours.get(t, 0) + g["minutes"] * w
    total = sum(hours.values()) or 1
    ranked = sorted(hours.items(), key=lambda x: -x[1])
    parts = [(t, m / total) for t, m in ranked[:top]]
    rest = 1 - sum(p for _, p in parts)
    if rest > 0.005:
        parts.append(("другое", rest))
    return parts


def fetch_image(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "steam-tracker/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return Image.open(io.BytesIO(r.read())).convert("RGB")
    except Exception:
        return None


def cover(appid, meta):
    m = meta.get(str(appid), {})
    return fetch_image(m.get("capsule") or "") or fetch_image(
        f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg")


def fit(img, w, h):
    r = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * r), round(img.height * r)), Image.Resampling.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def rounded(img, radius):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *img.size), radius, fill=255)
    out = Image.new("RGBA", img.size)
    out.paste(img, (0, 0), mask)
    return out


def ru_plural(n, a, b, c):
    n = abs(n) % 100
    d = n % 10
    return c if 10 < n < 20 else b if 1 < d < 5 else a if d == 1 else c


def draw(get_cover=cover):
    profile = json.loads((DATA / "profile.json").read_text("utf-8"))
    games = json.loads((DATA / "library.json").read_text("utf-8"))["games"]
    meta = json.loads((DATA / "meta.json").read_text("utf-8")) if (DATA / "meta.json").exists() else {}
    ach = json.loads((DATA / "achievements.json").read_text("utf-8")) if (DATA / "achievements.json").exists() else {}

    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    mid, small = font("Unbounded.ttf", 34, 700), font("Onest.ttf", 24, 500)

    # top-3 covers on the right, stacked
    top = [g for g in games if g["minutes"]][:3]
    y = 48
    for g in top:
        c = get_cover(g["appid"], meta)
        if c:
            tile = fit(c, 430, 160).convert("RGBA")
            shade = Image.new("RGBA", tile.size)
            sd = ImageDraw.Draw(shade)
            for i in range(60):  # dark fade under the hours label
                sd.line((0, 100 + i, 430, 100 + i), fill=(20, 17, 32, int(i * 3.6)))
            tile = rounded(Image.alpha_composite(tile, shade), 14)
            img.paste(tile, (722, y), tile)
        d.text((738, y + 122), f"{round(g['minutes'] / 60):,} ч".replace(",", " "), font=font("Unbounded.ttf", 24, 700),
               fill=PAPER, stroke_width=3, stroke_fill=INK)
        y += 178

    name = profile.get("name") or "Steam"
    title, size = f"Полка {name}", 64
    while d.textlength(title, font=font("Unbounded.ttf", size, 900)) > 640 and size > 30:
        size -= 2
    d.text((48, 40 + (64 - size) // 2), title, font=font("Unbounded.ttf", size, 900), fill=PAPER)
    hours = round(sum(g["minutes"] for g in games) / 60)
    got = sum(a.get("got", 0) for a in ach.values())
    perfect = sum(1 for a in ach.values() if a.get("total") and a["got"] == a["total"])
    stats = [
        (f"{hours:,}".replace(",", " "), ru_plural(hours, "час", "часа", "часов") + " в играх"),
        (f"{len(games)}", ru_plural(len(games), "игра", "игры", "игр") + " на полке"),
        (f"{got:,}".replace(",", " "), f"ачивок, {perfect} игр на 100%"),
        (f"{profile.get('level') or '—'}", "уровень Steam"),
    ]
    y = 150
    for num, label in stats:
        d.text((48, y), num, font=mid, fill=AMBER)
        w = d.textlength(num, font=mid)
        d.text((48 + w + 16, y + 9), label, font=small, fill=DIM)
        y += 68

    # genre DNA strip
    parts = dna(games, meta)
    x, y0, bw = 48, 470, 626
    for i, (t, p) in enumerate(parts):
        w = round(p * bw)
        d.rectangle((x, y0, x + w, y0 + 26), fill=DNA_COLORS[min(i, len(DNA_COLORS) - 1)])
        x += w
    lx, ly = 48, 512
    lab = font("Onest.ttf", 20, 500)
    for i, (t, p) in enumerate(parts[:4]):
        s = f"{t} {round(p * 100)}%"
        if lx + 20 + d.textlength(s, font=lab) > 674:
            lx, ly = 48, ly + 30
        d.rectangle((lx, ly + 6, lx + 12, ly + 18), fill=DNA_COLORS[i])
        d.text((lx + 20, ly), s, font=lab, fill=PAPER)
        lx += 20 + d.textlength(s, font=lab) + 22
    d.text((48, 580), "kireev-duty.github.io/steam-tracker", font=font("Onest.ttf", 18, 400), fill=DIM)
    return img


if __name__ == "__main__":
    if not (DATA / "library.json").exists():
        raise SystemExit("no library yet")
    draw().save(DATA / "card.png", optimize=True)
    print("card.png saved")
