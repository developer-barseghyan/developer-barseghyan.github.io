#!/usr/bin/env python3
"""Refresh what the site knows about each app, then run tools/build.py.

For an app with an App Store id, reads the public iTunes lookup (US storefront):
description, version, dates, size, languages, minimum iOS and the iPhone
screenshots, and saves the screenshots as WebP in assets/apps/<slug>/.
For an app without one (not released yet, or Android only), takes the
screenshots from the local project folder listed in LOCAL_SHOTS below, if it
exists on this Mac, and the description from data/descriptions/<slug>.txt.
YouTube thumbnails for the apps' demo videos are saved too.

Writes data/store/<slug>.json. Needs Pillow with WebP support (the macOS
system python3 has it).

    python3 tools/update_data.py            # every app
    python3 tools/update_data.py gps-test   # one app
"""
import io
import json
import os
import re
import sys
import urllib.request

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE = os.path.dirname(ROOT)

# Screenshots for apps that are not on the App Store yet (or only on Google Play),
# relative to the workspace folder that holds this site's checkout.
LOCAL_SHOTS = {
    "hand-and-foot": ("HandAndFoot/store/screenshots/phone", None),
    "land-terrain": ("LandTerrain/AppStore/out/6.9", None),
    "window-tint-meter": ("WindowTintMeter/docs/screenshots/out", "0"),
    "lemma": ("LogicPuzzles/Tools/AppStoreScreenshots/out/en/iphone", None),
    "binozoom-gps": ("Tigran/GPS Binocular Zoom Camera/marketing/screenshots/final/iphone-6.9", None),
    "light-meter": ("LightMeter/Screenshots/final/en-US", "0"),
}

SHOT_WIDTH = 600
UA = {"User-Agent": "Mozilla/5.0 (site build script)"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def save_webp(img, path, width):
    img = img.convert("RGB")
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, "WEBP", quality=80, method=6)
    return img.width, img.height


def clear_shots(folder):
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            if f.startswith("shot-"):
                os.remove(os.path.join(folder, f))


def store_data(app):
    raw = json.loads(fetch(f"https://itunes.apple.com/lookup?id={app['appStoreId']}&country=us&entity=software"))
    if not raw.get("results"):
        raise SystemExit(f"{app['slug']}: App Store lookup returned nothing")
    x = raw["results"][0]
    return {
        "source": "appstore",
        "trackName": x["trackName"],
        "description": x["description"],
        "version": x["version"],
        "released": x["releaseDate"][:10],
        "updated": x["currentVersionReleaseDate"][:10],
        "price": x.get("formattedPrice", "Free"),
        "priceValue": x.get("price", 0),
        "currency": x.get("currency", "USD"),
        "minimumOs": x["minimumOsVersion"],
        "sizeMB": round(int(x["fileSizeBytes"]) / 1e6),
        "languages": x["languageCodesISO2A"],
        "ageRating": x.get("contentAdvisoryRating", ""),
        "genres": x.get("genres", []),
        "bundleId": x["bundleId"],
        "ratingValue": x.get("averageUserRating"),
        "ratingCount": x.get("userRatingCount", 0),
        "remoteShots": x["screenshotUrls"],
    }


def main(only):
    apps = json.load(open(os.path.join(ROOT, "data/apps.json"), encoding="utf-8"))["apps"]
    for app in apps:
        slug = app["slug"]
        if only and slug not in only:
            continue
        folder = os.path.join(ROOT, "assets/apps", slug)
        shots = []
        if app.get("appStoreId"):
            data = store_data(app)
            clear_shots(folder)
            for i, url in enumerate(data.pop("remoteShots"), 1):
                # mzstatic serves any size: swap the trailing size for a large JPEG
                big = url.rsplit("/", 1)[0] + "/1290x0w.jpg"
                img = Image.open(io.BytesIO(fetch(big)))
                name = f"shot-{i:02d}.webp"
                w, h = save_webp(img, os.path.join(folder, name), SHOT_WIDTH)
                shots.append({"src": f"assets/apps/{slug}/{name}", "w": w, "h": h})
        else:
            data = {"source": "local"}
            desc = os.path.join(ROOT, "data/descriptions", slug + ".txt")
            data["description"] = open(desc, encoding="utf-8").read() if os.path.exists(desc) else ""
            src = LOCAL_SHOTS.get(slug)
            old = os.path.join(ROOT, "data/store", slug + ".json")
            if src and os.path.isdir(os.path.join(WORKSPACE, src[0])):
                clear_shots(folder)
                files = sorted(f for f in os.listdir(os.path.join(WORKSPACE, src[0]))
                               if f.lower().endswith((".png", ".jpg")) and (src[1] is None or f.startswith(src[1])))
                for i, f in enumerate(files, 1):
                    img = Image.open(os.path.join(WORKSPACE, src[0], f))
                    name = f"shot-{i:02d}.webp"
                    w, h = save_webp(img, os.path.join(folder, name), SHOT_WIDTH)
                    shots.append({"src": f"assets/apps/{slug}/{name}", "w": w, "h": h})
            elif os.path.exists(old):  # keep the screenshots imported earlier
                shots = json.load(open(old, encoding="utf-8")).get("screenshots", [])
        data["screenshots"] = shots
        demo = (app.get("videos") or {}).get("demo")
        if demo:
            img = Image.open(io.BytesIO(fetch(f"https://i.ytimg.com/vi/{demo}/maxresdefault.jpg")))
            w, h = save_webp(img, os.path.join(folder, "video.webp"), 800)
            data["videoThumb"] = {"src": f"assets/apps/{slug}/video.webp", "w": w, "h": h}
            data["videos"] = {}
            for kind, vid in app["videos"].items():
                info = {"id": vid}
                try:
                    info["title"] = json.loads(fetch(
                        f"https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={vid}"))["title"]
                    page = fetch(f"https://www.youtube.com/watch?v={vid}").decode("utf-8", "ignore")
                    m = re.search(r'itemprop="uploadDate" content="([^"]+)"', page) or re.search(r'"uploadDate":"([^"]+)"', page)
                    if m:
                        info["uploadDate"] = m.group(1)
                    m = re.search(r'"lengthSeconds":"(\d+)"', page)
                    if m:
                        info["seconds"] = int(m.group(1))
                except Exception as e:  # the page still builds without these
                    print(f"  {slug} {kind}: {e}")
                data["videos"][kind] = info
        os.makedirs(os.path.join(ROOT, "data/store"), exist_ok=True)
        with open(os.path.join(ROOT, "data/store", slug + ".json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"{slug}: {len(shots)} screenshots, {data.get('version', data['source'])}")


if __name__ == "__main__":
    main(set(sys.argv[1:]))
