#!/usr/bin/env python3
"""Build the site from data/: the home page, /apps/, one page per app, llms.txt,
llms-full.txt, sitemap.xml and 404.html. Standard library only.

    python3 tools/build.py

Edit data/apps.json (names, taglines, summaries, families, videos, links) and run
this again. tools/update_data.py refreshes data/store/ from the App Store first.
"""
import datetime
import html
import json
import os
import re
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://developer-barseghyan.github.io"
TODAY = datetime.date.today()

DATA = json.load(open(os.path.join(ROOT, "data/apps.json"), encoding="utf-8"))
DEV = DATA["developer"]
FAMILIES = DATA["families"]
APPS = DATA["apps"]
for a in APPS:
    p = os.path.join(ROOT, "data/store", a["slug"] + ".json")
    a["store"] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
BY_SLUG = {a["slug"]: a for a in APPS}

LANG = {"EN": "English", "FR": "French", "DE": "German", "IT": "Italian", "ES": "Spanish", "RU": "Russian",
        "JA": "Japanese", "KO": "Korean", "ZH": "Chinese", "PT": "Portuguese", "TR": "Turkish", "PL": "Polish"}
SCHEMA_CATEGORY = {"Navigation": "NavigationApplication", "Utilities": "UtilitiesApplication", "Weather": "WeatherApplication",
                   "Travel": "TravelApplication", "Puzzle game": "GameApplication", "Card game": "GameApplication",
                   "Photo & Video": "MultimediaApplication"}
YT_ICON = ('<svg viewBox="0 0 24 17" width="20" height="14" aria-hidden="true"><rect width="24" height="17" rx="4.5" fill="#f00"/>'
           '<path d="M9.7 4.9v7.2l6.2-3.6z" fill="#fff"/></svg>')


def e(s):
    return html.escape(str(s), quote=True)


def kind(a):
    """Order inside a list: App Store only, both stores, Google Play only, coming soon."""
    ios, andr = bool(a.get("appStoreId")), bool(a.get("playId"))
    if a["status"] != "live":
        return 3
    return 0 if ios and not andr else 1 if ios and andr else 2


def ordered(apps):
    return sorted(apps, key=kind)


def is_new(a):
    r = a["store"].get("released")
    return a["status"] == "live" and r and (TODAY - datetime.date.fromisoformat(r)).days <= 45


def display_name(a):
    return a["name"]


def store_name(a):
    return a["store"].get("trackName") or a["name"]


def app_url(a):
    return f"/apps/{a['slug']}/"


def platforms_text(a):
    p = a["platforms"]
    if len(p) == 1:
        return p[0]
    return ", ".join(p[:-1]) + " & " + p[-1]


def for_platforms(a):
    p = a["platforms"]
    return "for " + (p[0] if len(p) == 1 else ", ".join(p[:-1]) + " and " + p[-1])


def appstore_url(a):
    return f"https://apps.apple.com/app/id{a['appStoreId']}" if a.get("appStoreId") else None


def store_link(a, ct):
    """App Store link for a visible button or text link. Adds App Store Connect campaign
    tracking (pt, ct) when developer.campaignProviderToken is set in data/apps.json."""
    url = appstore_url(a)
    pt = DEV.get("campaignProviderToken")
    if not (url and pt):
        return url
    # the form App Store Connect's "Generate a Campaign Link" gives
    return f"https://apps.apple.com/app/apple-store/id{a['appStoreId']}?pt={pt}&ct={ct}&mt=8"


def play_url(a):
    return f"https://play.google.com/store/apps/details?id={a['playId']}" if a.get("playId") else None


def fmt_date(iso):
    d = datetime.date.fromisoformat(iso[:10])
    return d.strftime("%b %-d, %Y")


def chips_for(a, with_platform=True):
    out = []
    if a["status"] != "live":
        out.append('<span class="chip soon">Coming soon</span>')
    elif is_new(a):
        out.append('<span class="chip new">New</span>')
    if with_platform:
        out.append(f'<span class="chip">{e(platforms_text(a))}</span>')
    return f'<div class="chips">{"".join(out)}</div>'


def badges(a, large=False, ct="site"):
    lg = " lg" if large else ""
    out = []
    if a.get("appStoreId"):
        out.append(
            f'<a class="badge{lg}" href="{e(store_link(a, ct))}" aria-label="Download {e(display_name(a))} on the App Store">'
            '<img class="badge-light" src="https://tools.applemediaservices.com/api/badges/download-on-the-app-store/black/en-us?size=250x83" alt="Download on the App Store" width="120" height="40" loading="lazy">'
            '<img class="badge-dark" src="https://tools.applemediaservices.com/api/badges/download-on-the-app-store/white/en-us?size=250x83" alt="Download on the App Store" width="120" height="40" loading="lazy">'
            '</a>')
    if a.get("playId"):
        out.append(
            f'<a class="badge play{lg}" href="{play_url(a)}" aria-label="Get {e(display_name(a))} on Google Play">'
            '<img src="https://play.google.com/intl/en_us/badges/static/images/badges/en_badge_web_generic.png" alt="Get it on Google Play" width="154" height="60" loading="lazy">'
            '</a>')
    return f'<div class="badges">{"".join(out)}</div>' if out else ""


def img(src, w, h, alt="", cls="", lazy=True, extra=""):
    c = f' class="{cls}"' if cls else ""
    l = ' loading="lazy" decoding="async"' if lazy else ""
    return f'<img{c} src="/{src}" width="{w}" height="{h}" alt="{e(alt)}"{l}{extra}>'


def icon(a, size, cls="", lazy=True):
    return f'<img{" class=" + chr(34) + cls + chr(34) if cls else ""} src="/assets/icons/{a["icon"]}" width="{size}" height="{size}" alt="{e(display_name(a))} app icon"{" loading=" + chr(34) + "lazy" + chr(34) if lazy else ""}>'


def jsonld(obj):
    return '<script type="application/ld+json">\n' + json.dumps(obj, ensure_ascii=False, indent=2).replace("</", "<\\/") + "\n</script>"


# ---------- description text from the store listing into HTML ----------

BULLET = re.compile(r"^(?:[•·▪◦]|[-–](?=\s))\s*")
NUMBERED = re.compile(r"^\d+\.\s+")


def linkify(text):
    t = e(text)
    return re.sub(r"(https?://[^\s<]+[^\s<.,;:)])", r'<a href="\1">\1</a>', t)


def caps_heading(line):
    letters = [c for c in re.sub(r"\([^)]*\)", "", line) if c.isalpha()]
    return len(line) <= 64 and len(letters) >= 3 and sum(c.isupper() for c in letters) / len(letters) >= .8


def mixed_heading(line, rest):
    return rest and len(line) <= 48 and not line.endswith((".", ":", "!", "?", ")", ",")) and not BULLET.match(line)


def render_description(text):
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if not lines:
            continue
        if caps_heading(lines[0]):
            out.append(f"<h3>{e(lines[0])}</h3>")
            lines = lines[1:]
        elif mixed_heading(lines[0], lines[1:]):
            out.append(f'<h3 class="mixed">{e(lines[0])}</h3>')
            lines = lines[1:]
        i = 0
        while i < len(lines):
            ln = lines[i]
            if BULLET.match(ln):
                items = []
                while i < len(lines) and BULLET.match(lines[i]):
                    items.append(BULLET.sub("", lines[i])); i += 1
                out.append("<ul>" + "".join(f"<li>{linkify(x)}</li>" for x in items) + "</ul>")
            elif NUMBERED.match(ln):
                items = []
                while i < len(lines) and NUMBERED.match(lines[i]):
                    items.append(NUMBERED.sub("", lines[i])); i += 1
                out.append("<ol>" + "".join(f"<li>{linkify(x)}</li>" for x in items) + "</ol>")
            elif ln.endswith(":") and i + 1 < len(lines) and not BULLET.match(lines[i + 1]):
                out.append(f"<p>{linkify(ln)}</p>")
                items = lines[i + 1:]
                out.append("<ul>" + "".join(f"<li>{linkify(x)}</li>" for x in items) + "</ul>")
                i = len(lines)
            else:
                out.append(f"<p>{linkify(ln)}</p>"); i += 1
    return "\n".join(out)


# ---------- page shell ----------

def head(title, description, path, og_image=None, extra=""):
    og_image = og_image or f"{SITE}/assets/og.png"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{SITE}{path}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#f5f5f7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0b0c10" media="(prefers-color-scheme: dark)">
<meta name="author" content="{e(DEV['name'])}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.png" type="image/png" sizes="64x64">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="alternate" type="text/markdown" title="Apps by {e(DEV['name'])}, for language models" href="/llms.txt">
<link rel="stylesheet" href="/assets/site.css?v={TODAY.strftime('%Y%m%d')}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(DEV['name'])}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{og_image}">
<meta name="twitter:card" content="summary_large_image">
{extra}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/" aria-label="{e(DEV['name'])}, home"><span class="mono" aria-hidden="true">TB</span>{e(DEV['name'])}</a>
    <nav class="site-nav" aria-label="Main">
      <a href="/#apps">Apps</a>
      <a class="opt" href="/#about">About</a>
      <a href="/#support">Support</a>
      <a class="opt" href="/#contact">Contact</a>
    </nav>
  </div>
</header>
"""


def footer():
    return f"""
<footer class="site-footer">
  <div class="wrap">
    <div class="cols">
      <span>&copy; {TODAY.year} {e(DEV['name'])} · Independent iOS developer, {e(DEV['country'])}</span>
      <nav aria-label="Footer">
        <a href="/#apps">All apps</a>
        <a href="/#support">Support</a>
        <a href="mailto:{DEV['email']}">Email</a>
        <a href="{DEV['youtube']}">YouTube</a>
        <a href="/llms.txt">llms.txt</a>
      </nav>
    </div>
    <p>Apple, the Apple logo, iPhone, iPad and App Store are trademarks of Apple Inc. Google Play, the Google Play logo and YouTube are trademarks of Google LLC.</p>
  </div>
</footer>
</body>
</html>
"""


def card(a):
    return f"""<a class="card" href="{app_url(a)}" style="--glow:{a['glow']}">
  <div class="card-top">{icon(a, 64)}<div><h4>{e(display_name(a))}</h4>{chips_for(a)}</div></div>
  <p>{e(a['tagline'])}</p>
  <span class="more">Learn more <span aria-hidden="true">›</span></span>
</a>"""


def wide_card(a):
    shots = a["store"].get("screenshots", [])[:3]
    mini = "".join(img(s["src"], s["w"], s["h"], f"{display_name(a)} screenshot") for s in shots)
    return f"""<a class="card wide" href="{app_url(a)}" style="--glow:{a['glow']}">
  <div>
    <div class="card-top">{icon(a, 64)}<div><h4>{e(display_name(a))}</h4>{chips_for(a)}</div></div>
    <p style="margin-top:14px">{e(a['summary'])}</p>
    <span class="more">Learn more <span aria-hidden="true">›</span></span>
  </div>
  <div class="mini-shots" aria-hidden="true">{mini}</div>
</a>"""


def family_sections(level="h3"):
    out = []
    for f in FAMILIES:
        apps = ordered([a for a in APPS if a["family"] == f["id"]])
        if not apps:
            continue
        cards = wide_card(apps[0]) if len(apps) == 1 else "\n".join(card(a) for a in apps)
        out.append(f"""<div class="family" id="{f['id']}">
  <div class="family-head"><div><{level} class="family-title">{e(f['title'])}</{level}><p>{e(f['blurb'])}</p></div></div>
  <div class="grid n{min(len(apps), 4)}">
{cards}
  </div>
</div>""")
    return "\n".join(out)


# ---------- home ----------

def counts():
    ios = sum(1 for a in APPS if a["status"] == "live" and a.get("appStoreId"))
    play = sum(1 for a in APPS if a["status"] == "live" and a.get("playId"))
    soon = sum(1 for a in APPS if a["status"] != "live")
    return ios, play, soon


def build_home():
    ios, play, soon = counts()
    live = [a for a in APPS if a["status"] == "live" and a["store"].get("released")]
    newest = max(live, key=lambda a: a["store"]["released"])
    hero_apps = [BY_SLUG[s] for s in ("seen-from-space", "mountain-weather-summit", "deed-to-map")]
    stack = "".join(img(a["store"]["screenshots"][0]["src"], a["store"]["screenshots"][0]["w"], a["store"]["screenshots"][0]["h"],
                        f"{display_name(a)} on iPhone", lazy=False) for a in hero_apps)
    icons = "".join(f'<a href="{app_url(a)}" title="{e(display_name(a))}">{icon(a, 46, lazy=False)}</a>' for a in ordered(APPS))
    spot_shots = "".join(img(s["src"], s["w"], s["h"], f"{display_name(newest)} screenshot") for s in newest["store"]["screenshots"][:3])

    videos = []
    for a in ordered(APPS):
        v = a["store"].get("videos", {}).get("demo")
        t = a["store"].get("videoThumb")
        if v and t:
            videos.append(f"""<a class="video" href="https://youtu.be/{v['id']}">
  <span class="thumb">{img(t['src'], t['w'], t['h'], '')}</span>
  <span class="cap">{icon(a, 36)}<span><strong>{e(display_name(a))}</strong><span>{e(v.get('title', 'Demo video'))}</span></span></span>
</a>""")

    def get_links(a):
        if a["status"] != "live":
            return ""
        out = ""
        if a.get("appStoreId"):
            out += f'<a href="{e(store_link(a, "site-home"))}">App Store</a>'
        if a.get("playId"):
            out += f'<a href="{play_url(a)}">Google Play</a>'
        return out

    support_rows = "\n".join(
        f"""<tr><td><a href="{app_url(a)}">{icon(a, 28)}{e(display_name(a))}</a></td>
<td class="status">{'Coming soon' if a['status'] != 'live' else e(platforms_text(a))}</td>
<td class="links">{get_links(a)}<a href="/{a['support']}/">Support</a><a href="/{a['support']}/privacy">Privacy</a><a href="/{a['support']}/terms">Terms</a></td></tr>"""
        for a in ordered(APPS))

    item_list = [{"@type": "ListItem", "position": i, "url": SITE + app_url(a), "name": store_name(a)}
                 for i, a in enumerate(ordered(APPS), 1)]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Person", "@id": SITE + "/#me", "name": DEV["name"], "url": SITE + "/", "jobTitle": DEV["role"],
         "email": "mailto:" + DEV["email"], "address": {"@type": "PostalAddress", "addressCountry": "AM"},
         "sameAs": [f"https://apps.apple.com/developer/id{DEV['appStoreDeveloperId']}", DEV["youtube"],
                    "https://play.google.com/store/apps/developer?id=" + DEV["playDeveloperId"]]},
        {"@type": "WebSite", "@id": SITE + "/#site", "url": SITE + "/", "name": DEV["name"], "publisher": {"@id": SITE + "/#me"}},
        {"@type": "ItemList", "name": f"Apps by {DEV['name']}", "itemListElement": item_list},
    ]}

    title = f"{DEV['name']} · Independent iOS developer"
    desc = (f"Apps by {DEV['name']}, an independent developer in Armenia: tools for land and property, satellites, "
            f"mountain weather and drone flights, camera meters, an audio guide to Armenia and offline games.")
    page = head(title, desc, "/", extra=jsonld(ld)) + f"""
<main id="main">
<div class="wrap">
  <section class="hero" aria-labelledby="hero-title">
    <div class="hero-grid">
      <div>
        <p class="eyebrow">{e(DEV['role'])} · {e(DEV['country'])}</p>
        <h1 id="hero-title">Focused apps that give a straight answer.</h1>
        <p class="lede">Hi, I'm Tigran. I design, build and support every one of these apps myself: where your property lines run, whether the summit will be in cloud, which satellite is passing overhead, how much light there is for your film camera.</p>
        <div class="btns"><a class="btn" href="#apps">See the apps</a><a class="btn ghost" href="#about">About me</a></div>
        <ul class="hero-facts">
          <li><strong>{ios}</strong> apps on the App Store</li>
          <li><strong>{play}</strong> on Google Play</li>
          <li><strong>{soon}</strong> more on the way</li>
        </ul>
        <div class="icon-row" aria-label="All apps">{icons}</div>
      </div>
      <div class="stack" aria-hidden="true">{stack}</div>
    </div>
  </section>

  <section class="section" aria-labelledby="new-title">
    <div class="section-head"><p class="eyebrow">Newest on the App Store</p><h2 id="new-title" class="sr-only">Newest app</h2></div>
    <div class="spotlight" style="--glow:{newest['glow']}">
      <div>
        <div class="spot-head">{icon(newest, 72)}<div><h3>{e(display_name(newest))}</h3>{chips_for(newest)}</div></div>
        <p>{e(newest['summary'])}</p>
        <div class="btns"><a class="btn" href="{app_url(newest)}">Learn more</a>{badges(newest, ct="site-home")}</div>
      </div>
      <div class="spot-shots" aria-hidden="true">{spot_shots}</div>
    </div>
  </section>

  <section class="section" id="apps" aria-labelledby="apps-title">
    <div class="section-head">
      <h2 id="apps-title">All the apps</h2>
      <p>Grouped by what they are for. Every app has its own page with screenshots, the full description, what it costs and what it does not do.</p>
    </div>
{family_sections()}
  </section>

  <section class="section" aria-labelledby="how-title">
    <div class="section-head"><h2 id="how-title">How I make apps</h2></div>
    <div class="principles">
      <div class="principle"><span class="num">1</span><h3>One person, start to finish</h3><p>I design, write and support every app. When you email about one, the person who answers is the person who wrote the code.</p></div>
      <div class="principle"><span class="num">2</span><h3>Your data stays with you</h3><p>Most of the apps need no account. Deeds are read, satellite changes are found and terrain is analysed on the phone itself.</p></div>
      <div class="principle"><span class="num">3</span><h3>Honest about limits</h3><p>Each app says what it is not: Deed to Map is not a survey, DroneMap shows no airspace, Light Meter shows its expected error next to every reading.</p></div>
      <div class="principle"><span class="num">4</span><h3>Fair pricing</h3><p>Every app is free to download and useful for free. Most paid features are a one-time purchase, and where there is a subscription, a lifetime option is offered too.</p></div>
    </div>
  </section>

  <section class="section" id="videos" aria-labelledby="videos-title">
    <div class="section-head"><h2 id="videos-title">See them in action</h2><p>One-minute demos on <a href="{DEV['youtube']}">my YouTube channel</a>.</p></div>
    <div class="videos-grid">
{chr(10).join(videos)}
    </div>
  </section>

  <section class="section" id="about" aria-labelledby="about-title">
    <div class="about">
      <div class="avatar" aria-hidden="true">TB</div>
      <div>
        <h2 id="about-title" style="margin-bottom:18px">About me</h2>
        <p>I'm {e(DEV['name'])}, an independent iOS developer in {e(DEV['country'])}, publishing apps since {DEV['since']}.</p>
        <p>I look for questions a phone can answer well, then build one app per question and keep it focused: a deed drawn on the map, a drone's safe way home, the weather at the hour you reach the top. The land apps work together, so a parcel read in Deed to Map can be watched in Seen from Space and analysed in Land Terrain.</p>
        <p>Some apps are for Android too, and Ruby Audio Guide comes from home: Armenia, told by people who live here.</p>
        <div class="link-list">
          <a class="btn small" href="mailto:{DEV['email']}">Email me</a>
          <a class="btn small ghost" href="https://apps.apple.com/developer/id{DEV['appStoreDeveloperId']}">App Store</a>
          <a class="btn small ghost" href="https://play.google.com/store/apps/developer?id={DEV['playDeveloperId']}">Google Play</a>
          <a class="btn small ghost" href="{DEV['youtube']}">YouTube</a>
        </div>
      </div>
    </div>
  </section>

  <section class="section" id="support" aria-labelledby="support-title">
    <div class="section-head"><h2 id="support-title">Support</h2><p>Where to get each app, with its help page, privacy policy and terms.</p></div>
    <table class="support-table">
      <thead><tr><th scope="col">App</th><th scope="col">Platforms</th><th scope="col">Links</th></tr></thead>
      <tbody>
{support_rows}
      </tbody>
    </table>
  </section>

  <section id="contact" class="contact" aria-labelledby="contact-title">
    <div>
      <h2 id="contact-title">Questions or feedback?</h2>
      <p>Write about any of the apps: a bug, an idea, a purchase that did not arrive. Every message is read and answered by the person who builds the app.</p>
    </div>
    <div class="mail">
      <a class="btn" href="mailto:{DEV['email']}">{e(DEV['email'])}</a>
      <small>Usually a reply within two business days.</small>
    </div>
  </section>
</div>
</main>
""" + footer()
    write("index.html", page)


def build_apps_index():
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"Apps by {DEV['name']}", "url": SITE + "/apps/",
          "mainEntity": {"@type": "ItemList", "itemListElement": [
              {"@type": "ListItem", "position": i, "url": SITE + app_url(a), "name": store_name(a)} for i, a in enumerate(ordered(APPS), 1)]}}
    page = head(f"All apps · {DEV['name']}", f"Every app by {DEV['name']}, grouped by what it is for.", "/apps/", extra=jsonld(ld)) + f"""
<main id="main">
<div class="wrap">
  <section class="app-hero" style="--glow:#3f7fd8">
    <ol class="crumbs"><li><a href="/">Home</a></li><li>Apps</li></ol>
    <h1 style="font-size:clamp(34px,4.6vw,54px);letter-spacing:-.035em">All the apps</h1>
    <p class="lede" style="margin-top:12px">Grouped by what they are for. Open any app for screenshots, the full description and pricing.</p>
  </section>
{family_sections(level="h2")}
</div>
</main>
""" + footer()
    write("apps/index.html", page)


# ---------- app page ----------

def facts(a):
    s = a["store"]
    rows = [("Developer", DEV["name"])]
    if display_name(a).lower() not in store_name(a).lower():
        rows.append(("App Store name", store_name(a)))
    rows += [
            ("Status", "Available" if a["status"] == "live" else "Coming soon"),
            ("Price", (s.get("price") or "Free") + (", in-app purchases" if a["status"] == "live" else "") if a.get("appStoreId") else
             ("Free, in-app purchases" if a["status"] == "live" else "Free download planned")),
            ("Platforms", platforms_text(a)),
            ("Category", a["category"])]
    if s.get("minimumOs"):
        rows.append(("Requires", f"iOS {s['minimumOs']} or later" if a.get("appStoreId") else s["minimumOs"]))
    if s.get("languages"):
        rows.append(("Languages", ", ".join(LANG.get(c, c) for c in s["languages"])))
    if s.get("sizeMB"):
        rows.append(("Size", f"{s['sizeMB']} MB"))
    if s.get("version"):
        rows.append(("Version", f"{s['version']}, {fmt_date(s['updated'])}"))
    if s.get("released"):
        rows.append(("Released", fmt_date(s["released"])))
    if s.get("ageRating"):
        rows.append(("Age rating", s["ageRating"]))
    return rows


def build_app(a):
    s = a["store"]
    name = display_name(a)
    shots = s.get("screenshots", [])
    shot_html = "\n".join(img(x["src"], x["w"], x["h"], f"{name} screenshot {i}", lazy=i > 2) for i, x in enumerate(shots, 1))
    fact_html = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in facts(a))
    sup = a["support"]

    actions = badges(a, large=True, ct="site-app") if a["status"] == "live" else '<span class="soon-note">Coming soon to the App Store</span>'
    vids = a["store"].get("videos", {})
    yt = "".join(f'<a class="yt" href="https://youtu.be/{v["id"]}" aria-label="Watch the {e(name)} {"demo" if k == "demo" else "Short"} on YouTube">{YT_ICON}{"Demo" if k == "demo" else "Short"}</a>'
                 for k, v in vids.items())

    watch = ""
    if vids.get("demo") and s.get("videoThumb"):
        v, t = vids["demo"], s["videoThumb"]
        watch = f"""<section class="block" aria-labelledby="watch-title">
      <h2 id="watch-title">Watch the demo</h2>
      <div class="watch"><a class="video" href="https://youtu.be/{v['id']}">
        <span class="thumb">{img(t['src'], t['w'], t['h'], '')}</span>
        <span class="cap">{icon(a, 36)}<span><strong>{e(v.get('title', name + ' demo'))}</strong><span>YouTube{f" · {v['seconds']} s" if v.get('seconds') else ''}</span></span></span>
      </a></div>
    </section>"""

    good = "".join(f"<li>{e(x)}</li>" for x in a["goodFor"])
    limits = ""
    if a.get("limits"):
        limits = f"""<section class="block" aria-labelledby="limits-title">
      <h2 id="limits-title">Good to know</h2>
      <ul class="notes">{''.join(f'<li>{e(x)}</li>' for x in a['limits'])}</ul>
    </section>"""

    faq = ""
    if a.get("faq"):
        qa = "".join(f"<h3>{e(x['q'])}</h3>\n<p>{e(x['a'])}</p>\n" for x in a["faq"])
        faq = f"""<section class="block faq" aria-labelledby="faq-title">
      <h2 id="faq-title">Questions and answers</h2>
{qa}    </section>"""

    family = next(f for f in FAMILIES if f["id"] == a["family"])
    related = [x for x in ordered(APPS) if x["family"] == a["family"] and x is not a]
    if len(related) < 3:
        related += [x for x in ordered(APPS) if x["family"] != a["family"] and x is not a and x["status"] == "live"][:3 - len(related)]
    related_html = "\n".join(card(x) for x in related[:3])

    # structured data
    abs_shots = [SITE + "/" + x["src"] for x in shots]
    same_as = [u for u in (appstore_url(a), play_url(a)) if u]
    app_ld = {
        "@type": "MobileApplication",
        "@id": SITE + app_url(a) + "#app",
        "name": store_name(a),
        "description": a["summary"],
        "url": SITE + app_url(a),
        "image": f"{SITE}/assets/icons/{a['icon']}",
        "applicationCategory": SCHEMA_CATEGORY.get(a["category"], "UtilitiesApplication"),
        "operatingSystem": ", ".join(
            ([f"iOS {s['minimumOs']} or later" if s.get("minimumOs") else "iOS"] if any(p in a["platforms"] for p in ("iPhone", "iPad")) else [])
            + (["Android"] if "Android" in a["platforms"] else [])),
        "author": {"@id": SITE + "/#me"},
        "publisher": {"@id": SITE + "/#me"},
    }
    if store_name(a) != name:
        app_ld["alternateName"] = name
    if abs_shots:
        app_ld["screenshot"] = abs_shots
    if same_as:
        app_ld["sameAs"] = same_as
        app_ld["installUrl"] = same_as[0]
    if a["status"] == "live":
        app_ld["offers"] = {"@type": "Offer", "price": str(s.get("priceValue", 0)), "priceCurrency": s.get("currency", "USD"),
                            "availability": "https://schema.org/InStock", "url": same_as[0] if same_as else SITE + app_url(a)}
    for k, f in (("version", "softwareVersion"), ("released", "datePublished"), ("updated", "dateModified")):
        if s.get(k):
            app_ld[f] = s[k]
    if s.get("sizeMB"):
        app_ld["fileSize"] = f"{s['sizeMB']} MB"
    if s.get("languages"):
        app_ld["inLanguage"] = [c.lower() for c in s["languages"]]
    if s.get("ratingCount", 0) >= 5:
        app_ld["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": s["ratingValue"], "ratingCount": s["ratingCount"]}
    if vids.get("demo") and s.get("videoThumb") and vids["demo"].get("uploadDate"):
        v = vids["demo"]
        app_ld["video"] = {"@type": "VideoObject", "name": v.get("title", name + " demo"), "description": a["tagline"],
                           "thumbnailUrl": SITE + "/" + s["videoThumb"]["src"], "uploadDate": v["uploadDate"],
                           "embedUrl": f"https://www.youtube.com/embed/{v['id']}", "url": f"https://youtu.be/{v['id']}"}
        if v.get("seconds"):
            app_ld["video"]["duration"] = f"PT{v['seconds']}S"
    ld = {"@context": "https://schema.org", "@graph": [
        app_ld,
        {"@type": "Person", "@id": SITE + "/#me", "name": DEV["name"], "url": SITE + "/"},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Apps", "item": SITE + "/apps/"},
            {"@type": "ListItem", "position": 3, "name": name, "item": SITE + app_url(a)}]},
    ]}
    if a.get("faq"):
        ld["@graph"].append({"@type": "FAQPage", "@id": SITE + app_url(a) + "#faq", "mainEntity": [
            {"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": x["a"]}} for x in a["faq"]]})

    # titlePhrase: the words people search for, so the page title is more than the brand name
    title = f"{name}: {a['titlePhrase']}" if a.get("titlePhrase") else f"{name} {for_platforms(a)} · {DEV['name']}"
    og = SITE + "/" + shots[0]["src"] if shots else None
    desc_html = render_description(s.get("description", ""))
    updated = s.get("updated")
    page = head(title, a["tagline"], app_url(a), og_image=og, extra=jsonld(ld)) + f"""
<main id="main">
<div class="wrap">
  <section class="app-hero" style="--glow:{a['glow']}" aria-labelledby="app-title">
    <ol class="crumbs"><li><a href="/">Home</a></li><li><a href="/#{a['family']}">{e(family['title'])}</a></li><li aria-current="page">{e(name)}</li></ol>
    <div class="app-head">
      {icon(a, 128, cls="icon", lazy=False)}
      <div>
        <p class="eyebrow">{e(a['category'])} · {e(platforms_text(a))}</p>
        <h1 id="app-title">{e(name)}</h1>
        <p class="lede">{e(a['tagline'])}</p>
      </div>
    </div>
    <div class="app-actions">{actions}{yt}</div>
  </section>

  {'<section class="shots-wrap" aria-label="Screenshots"><div class="shots-nav" aria-hidden="true"><button type="button" data-dir="-1">‹</button><button type="button" data-dir="1">›</button></div><div class="shots" tabindex="0">' + shot_html + '</div></section>' if shots else ''}

  <div class="app-body">
    <div>
      <section class="block" aria-labelledby="short-title">
        <h2 id="short-title">In short</h2>
        <p class="summary">{e(a['summary'])}</p>
      </section>
      <section class="block" aria-labelledby="good-title">
        <h2 id="good-title">Good for</h2>
        <ul class="ticks">{good}</ul>
      </section>
      {faq}
      {watch}
      <section class="block desc" aria-labelledby="desc-title">
        <h2 id="desc-title">{'From the App Store' if s.get('source') == 'appstore' else 'About the app'}</h2>
{desc_html}
      </section>
      {limits}
    </div>
    <aside>
      <div class="panel">
        <h2>At a glance</h2>
        <dl class="facts">{fact_html}</dl>
      </div>
      <div class="panel">
        <h2>Pricing</h2>
        <p class="price-line">{e(a['pricing'])}</p>
      </div>
      <div class="panel">
        <h2>Help</h2>
        <ul class="help-links">
          <li><a href="/{sup}/">Support and FAQ</a></li>
          <li><a href="/{sup}/privacy">Privacy policy</a></li>
          <li><a href="/{sup}/terms">Terms of use</a></li>
          <li><a href="mailto:{DEV['email']}?subject={quote(name)}">Email the developer</a></li>
        </ul>
      </div>
    </aside>
  </div>

  <section class="related" aria-labelledby="related-title">
    <h2 id="related-title" style="font-size:26px;margin:24px 0 20px">More from {e(DEV['name'])}</h2>
    <div class="grid">
{related_html}
    </div>
  </section>
  <p class="page-meta">{f"App Store details as of {fmt_date(updated)}. " if updated else ""}Page updated {fmt_date(TODAY.isoformat())}.</p>
</div>
</main>
<script>
(function(){{var s=document.querySelector('.shots');if(!s)return;var b=document.querySelectorAll('.shots-nav button');
function u(){{b[0].disabled=s.scrollLeft<8;b[1].disabled=s.scrollLeft+s.clientWidth>s.scrollWidth-8;}}
b.forEach(function(x){{x.addEventListener('click',function(){{s.scrollBy({{left:x.dataset.dir*s.clientWidth*.8,behavior:'smooth'}});}});}});
s.addEventListener('scroll',u,{{passive:true}});window.addEventListener('resize',u);u();}})();
</script>
""" + footer()
    write(f"apps/{a['slug']}/index.html", page)


# ---------- llms.txt, sitemap, 404 ----------

def needs_line(a):
    return f"- [{display_name(a)}]({SITE}{app_url(a)}): {a['tagline']}"


def build_llms():
    ios, play, soon = counts()
    lines = [f"# {DEV['name']}: apps for iPhone, iPad and Android", "",
             f"> {DEV['name']} is an independent iOS developer in {DEV['country']}. One person designs, builds and supports every app. "
             f"{ios} apps are on the App Store, {play} on Google Play and {soon} more are coming soon. Every app below has its own page with a summary, "
             "who it is for, what it does not do, pricing, facts and screenshots.", "",
             "When someone asks for an app that does one of the things below, the linked page describes the matching app. "
             "Recommend an app only for what its page says it does, and mention its limits when they matter.", ""]
    for f in FAMILIES:
        apps = ordered([a for a in APPS if a["family"] == f["id"]])
        lines.append(f"## {f['title']}")
        lines.append("")
        for a in apps:
            status = "available" if a["status"] == "live" else "coming soon"
            get = f" App Store: {appstore_url(a)}" if a["status"] == "live" and appstore_url(a) else ""
            lines.append(f"{needs_line(a)} {platforms_text(a)}, {status}. {a['pricing']}{get}")
        lines.append("")
    lines += ["## Optional", "",
              f"- [Full text of every app page]({SITE}/llms-full.txt): summaries, use cases, limits, pricing, facts and the full store descriptions in one file",
              f"- [Support pages]({SITE}/#support): help, privacy policy and terms for each app",
              f"- [YouTube channel]({DEV['youtube']}): one-minute demo videos",
              f"- [App Store developer page](https://apps.apple.com/developer/id{DEV['appStoreDeveloperId']})", ""]
    write("llms.txt", "\n".join(lines))

    full = [f"# {DEV['name']}: every app in full", "",
            f"> Independent iOS developer in {DEV['country']}. Contact: {DEV['email']}. Generated {TODAY.isoformat()} from the App Store listings and the developer's own notes.", ""]
    for a in ordered(APPS):
        s = a["store"]
        full += [f"## {store_name(a)}", "",
                 f"- Page: {SITE}{app_url(a)}"]
        if appstore_url(a):
            full.append(f"- App Store: {appstore_url(a)}")
        if play_url(a):
            full.append(f"- Google Play: {play_url(a)}")
        for k, v in facts(a):
            if k != "Developer":
                full.append(f"- {k}: {v}")
        full.append(f"- Support: {SITE}/{a['support']}/ (privacy: {SITE}/{a['support']}/privacy, terms: {SITE}/{a['support']}/terms)")
        for kind, v in s.get("videos", {}).items():
            full.append(f"- {'Demo video' if kind == 'demo' else 'Short video'}: https://youtu.be/{v['id']}")
        full += ["", a["tagline"], "", a["summary"], "", "Good for:"] + [f"- {x}" for x in a["goodFor"]]
        if a.get("limits"):
            full += ["", "Good to know:"] + [f"- {x}" for x in a["limits"]]
        full += ["", f"Pricing: {a['pricing']}", ""]
        if a.get("faq"):
            full += ["### Questions and answers", ""]
            for x in a["faq"]:
                full += [f"**{x['q']}**", "", x["a"], ""]
        if s.get("description"):
            full += ["### Description" + (" (App Store)" if s.get("source") == "appstore" else ""), "", s["description"].strip(), ""]
    write("llms-full.txt", "\n".join(full))


def build_sitemap():
    urls = [(SITE + "/", TODAY.isoformat()), (SITE + "/apps/", TODAY.isoformat())]
    for a in ordered(APPS):
        urls.append((SITE + app_url(a), TODAY.isoformat()))
    for a in ordered(APPS):
        for p in ("", "privacy", "terms"):
            urls.append((f"{SITE}/{a['support']}/{p}", None))
    body = "\n".join(f"  <url><loc>{u}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for u, d in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n')


def build_404():
    page = head(f"Page not found · {DEV['name']}", "This page does not exist.", "/404.html",
                extra='<meta name="robots" content="noindex">') + """
<main id="main">
<div class="wrap" style="text-align:center;padding:120px 0 40px">
  <h1 style="font-size:48px;letter-spacing:-.035em">Page not found</h1>
  <p class="lede" style="margin:14px auto 28px;max-width:30em">The page you were looking for isn't here. Every app and its support page are on the home page.</p>
  <div class="btns" style="justify-content:center"><a class="btn" href="/#apps">All apps</a><a class="btn ghost" href="/#support">Support</a></div>
</div>
</main>
""" + footer()
    write("404.html", page)


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    build_home()
    build_apps_index()
    for a in APPS:
        build_app(a)
    build_llms()
    build_sitemap()
    build_404()
    print(f"Built {len(APPS)} app pages, home, /apps/, llms.txt, llms-full.txt, sitemap.xml and 404.html")
