"""Copy new local Steam screenshots into screens/ (compressed) and update data/screens_local.json.

python add_screens.py                  # auto-find Steam, take everything new
python add_screens.py --appid 730      # only one game
python add_screens.py --from D:\\pics --appid 730   # any folder of images for a game
Then commit screens/ and data/screens_local.json (or just push, the dashboard picks them up).
"""
import argparse
import json
import os
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow is needed: pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "screens"
MANIFEST = ROOT / "data" / "screens_local.json"
STEAM_ID = int(os.environ.get("STEAM_ID", "76561198168227104"))
ACCOUNT_ID = STEAM_ID - 76561197960265728
EXT = {".jpg", ".jpeg", ".png", ".webp"}


def steam_path():
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                return Path(winreg.QueryValueEx(k, "SteamPath")[0])
        except OSError:
            pass
    for p in (r"C:\Program Files (x86)\Steam", "~/.steam/steam", "~/.local/share/Steam"):
        p = Path(p).expanduser()
        if p.exists():
            return p
    return None


def sources(args):
    if args.src:
        yield int(args.appid or 0), Path(args.src)
        return
    base = steam_path()
    remote = base / "userdata" / str(ACCOUNT_ID) / "760" / "remote" if base else None
    if not remote or not remote.exists():
        sys.exit(f"Steam screenshots folder not found ({remote}). Use --from <folder> --appid <id>.")
    for d in sorted(remote.iterdir()):
        if d.is_dir() and d.name.isdigit() and (not args.appid or d.name == str(args.appid)):
            yield int(d.name), d / "screenshots"


def names():
    lib = ROOT / "data" / "library.json"
    if lib.exists():
        return {g["appid"]: g["name"] for g in json.loads(lib.read_text("utf-8"))["games"]}
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--appid", type=int)
    ap.add_argument("--from", dest="src")
    ap.add_argument("--max", type=int, default=1920, help="long side of the full image")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST.read_text("utf-8")) if MANIFEST.exists() else []
    have = {m["src"] for m in manifest}
    titles = names()
    added = 0
    for appid, folder in sources(args):
        if not folder.exists():
            continue
        for f in sorted(folder.iterdir()):
            if f.suffix.lower() not in EXT or not f.is_file():
                continue
            rel = f"screens/{appid}/{f.stem}.webp"
            if rel in have:
                continue
            dst = ROOT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(f) as im:
                im = im.convert("RGB")
                full = im.copy()
                full.thumbnail((args.max, args.max))
                full.save(dst, "WEBP", quality=82)
                im.thumbnail((520, 520))
                im.save(dst.with_name(f.stem + ".thumb.webp"), "WEBP", quality=75)
            manifest.append({
                "src": rel, "thumb": rel.replace(".webp", ".thumb.webp"), "appid": appid,
                "game": titles.get(appid, ""), "time": int(f.stat().st_mtime), "source": "local",
            })
            added += 1
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=0), "utf-8")
    print(f"added {added}, total {len(manifest)}")


if __name__ == "__main__":
    main()
