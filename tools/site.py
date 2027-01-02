#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pure-stdlib static site builder, hard gate, publisher, and rollback tool.

Commands:
  python tools/site.py build                  Build in memory -> run all gates -> atomic swap dist/
  python tools/site.py check                  Verify dist/ == fresh build and passes all gates
  python tools/site.py ship <paths...> --message MSG [--yes] [--timeout SEC]
                                              Gate -> stage explicit paths -> 1 commit -> push -> verify live
  python tools/site.py revert <commit> [--yes] [--timeout SEC]
                                              Clean tree check -> git revert -> gate -> push -> verify live
  python tools/site.py verify-live [--commit SHA] [--timeout SEC]
                                              Verify GitHub Pages deployment & public exposure boundaries
Only Python standard library is used. Never edit dist/ by hand; edit content/, templates/,
assets/, site.json and run build + check.
"""
import argparse
import html
import json
import os
import pathlib
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1]
KIT_LOCK = ROOT / "kit.lock.json"
LEGACY_JSON = ROOT / "legacy.json"
TOKEN_RE = re.compile(r"@@([A-Z0-9_]+)@@")
ALLOWED_ASSET_EXT = {".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".woff2", ".txt"}
FORBIDDEN_DIST_EXT = {".md", ".pdf", ".py", ".ps1", ".sh", ".bat", ".zip", ".7z", ".tar", ".gz",
                      ".bak", ".orig", ".rej", ".pyc", ".env", ".key", ".pem", ".json"}
ALLOWED_CSS_ASSET_EXT = ALLOWED_ASSET_EXT - {".txt"}
MAX_HREF_ANCHOR_IDS = 20000

PREPAINT_JS = (
    '(function(){var p="dark";try{p=localStorage.getItem("ar-theme-pref")||"dark";'
    'if(["auto","light","dark"].indexOf(p)<0){var l=localStorage.getItem("astro_theme");'
    'p=(l==="light"||l==="dark")?l:"dark";}}catch(e){}'
    'var d=p==="dark"||(p==="auto"&&window.matchMedia&&window.matchMedia("(prefers-color-scheme: dark)").matches);'
    'document.documentElement.setAttribute("data-theme",d?"dark":"light");'
    'document.documentElement.setAttribute("data-theme-pref",p);})();'
)

SVG_MONITOR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-5v2h3v2H6v-2h3v-2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zm0 2v10h16V7H4z"/></svg>'
SVG_SUN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 7a5 5 0 1 1 0 10 5 5 0 0 1 0-10zm0-6h1.5v3.5H10.5V1H12zm0 20h1.5v2.5H10.5V21H12zM3.5 11H1v2h2.5v-2zm19.5 0H20.5v2H23v-2zM4.9 3.2L7.3 5.6 5.8 7.1 3.4 4.7l1.5-1.5zm14.2 15.2l2.4 2.4-1.5 1.5-2.4-2.4 1.5-1.5zM19.1 3.2l1.5 1.5-2.4 2.4-1.5-1.5 2.4-2.4zM4.9 18.4l1.5 1.5-2.4 2.4-1.5-1.5 2.4-2.4z"/></svg>'
SVG_MOON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'


def theme_switch_html(lang):
    al, ll, dl = ("自动", "浅色", "深色") if lang == "zh" else ("Auto", "Light", "Dark")
    aria = "外观模式：自动跟随系统、浅色、深色" if lang == "zh" else "Color theme: Auto follow system, Light, Dark"
    return (
        f'<div class="theme-switch" role="group" aria-label="{aria}">'
        f'<button type="button" class="theme-btn" data-set-theme="auto" aria-pressed="false">{SVG_MONITOR}<span>{al}</span></button>'
        f'<button type="button" class="theme-btn" data-set-theme="light" aria-pressed="false">{SVG_SUN}<span>{ll}</span></button>'
        f'<button type="button" class="theme-btn active" data-set-theme="dark" aria-pressed="true">{SVG_MOON}<span>{dl}</span></button>'
        '</div>'
    )


def esc(s):
    return html.escape(str(s), quote=True)


def en_rel_for(zh_rel):
    if not zh_rel.endswith(".html"):
        raise ValueError(f"page zh path must end in .html: {zh_rel}")
    return zh_rel[:-len(".html")] + ".en.html"


def page_en_rel(page):
    return en_rel_for(page["zh"])


def page_langs(page):
    return ("zh",) if page.get("noindex") else ("zh", "en")


def public_url(site, rel):
    base = site["base_path"].rstrip("/")
    if rel == "index.html":
        return site["origin"].rstrip("/") + base + "/"
    if rel.endswith("/index.html"):
        return site["origin"].rstrip("/") + base + "/" + rel[:-len("index.html")]
    return site["origin"].rstrip("/") + base + "/" + rel


def rel_href(from_rel, to_rel):
    base_dir = posixpath.dirname(from_rel) or "."
    return posixpath.relpath(to_rel, base_dir)


def is_release0():
    return LEGACY_JSON.exists()


def load_site():
    if is_release0():
        lg = json.loads(LEGACY_JSON.read_text(encoding="utf-8"))
        s = dict(lg["site"])
        s["pages"] = [{"key": rel, "zh": rel} for rel in lg["pages"]]
        s["_legacy"] = lg
        return s
    return json.loads((ROOT / "site.json").read_text(encoding="utf-8"))


def sha256_bytes(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def kit_lock_errors(require_shared=True):
    """Shared kit integrity: every file listed in kit.lock.json must match its sha256.
    Fix drift by editing the Tools/site-kit master and running `python site_kit.py sync`."""
    errs = []
    if not KIT_LOCK.exists():
        return ["kit.lock.json missing — shared kit not synced (run site_kit.py sync from the Tools site-kit master)"]
    try:
        lock = json.loads(KIT_LOCK.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"kit.lock.json unreadable: {e}"]
    files = lock.get("files") or {}
    if not files:
        errs.append("kit.lock.json has empty files map")
    for rel, want in sorted(files.items()):
        p = (ROOT / rel).resolve()
        if ROOT.resolve() not in p.parents:
            errs.append(f"kit.lock.json unsafe path: {rel}")
            continue
        if not p.exists():
            errs.append(f"kit drift: missing shared file {rel}")
        elif sha256_bytes(p.read_bytes()) != want:
            errs.append(f"kit drift: {rel} differs from kit.lock.json (edit the kit master, then run site_kit.py sync)")
    if (ROOT / "templates").is_dir():
        for f in sorted((ROOT / "templates").rglob("*")):
            if f.is_file():
                rel = f.relative_to(ROOT).as_posix()
                if rel not in files:
                    errs.append(f"kit drift: unregistered file in templates/: {rel}")
    required = ["tools/site.py", ".github/workflows/pages.yml"]
    if require_shared:
        required += ["assets/js/site.js", "assets/js/starfield.js", "assets/css/kit.css", "templates/layout-site.html"]
    for rel in required:
        if rel not in files:
            errs.append(f"kit.lock.json missing mandatory shared file: {rel}")
    return errs


CANONICAL_PAGES_YML = '''name: Deploy Pages

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  build-deploy:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - name: Checkout
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1

      - name: Build and gate static site
        run: |
          python3 tools/site.py build
          python3 tools/site.py check

      - name: Configure Pages
        uses: actions/configure-pages@45bfe0192ca1faeb007ade9deae92b16b8254a0d # v6.0.0

      - name: Upload dist artifact
        uses: actions/upload-pages-artifact@fc324d3547104276b827a68afc52ff2a11cc49c9 # v5.0.0
        with:
          path: './dist'

      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@cd2ce8fcbc39b97be8ca5fce6e763baed58fa128 # v5.0.0
'''


# ---------------- HTML parsing ----------------

class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.tag_counts = {}
        self.ids = set()
        self.dup_ids = set()
        self.hrefs = []
        self.srcs = []
        self.root_rel_assets = []
        self.title_parts = []
        self.in_title = False
        self.body_parts = []
        self.invisible_depth = 0
        self.script_inline_texts = []
        self._cur_script = None
        self.html_lang = None
        self.html_attrs = {}
        self.data_attr_tags = 0
        self.main_count = 0
        self.stat_items = []
        self._stat_stack = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "stat-num" in (d.get("class") or "").split():
            self._stat_stack.append({"tag": tag, "attrs": d, "parts": []})
        line, col = self.getpos()
        self.tags.append((tag, d, line, col))
        self.tag_counts[tag] = self.tag_counts.get(tag, 0) + 1
        if tag == "main":
            self.main_count += 1
        if tag == "html":
            self.html_lang = d.get("lang")
            self.html_attrs = d
        if "id" in d:
            if d["id"] in self.ids:
                self.dup_ids.add(d["id"])
            self.ids.add(d["id"])
        if "href" in d:
            self.hrefs.append(d["href"])
        for sk in ("src", "poster"):
            if sk in d:
                self.srcs.append(d[sk])
        if "srcset" in d:
            for part in d["srcset"].split(","):
                u = part.strip().split(" ")[0]
                if u:
                    self.srcs.append(u)
        if "data-en" in d or "data-zh" in d:
            self.data_attr_tags += 1
        if tag in ("script", "style", "noscript"):
            self.invisible_depth += 1
        if tag == "script" and not d.get("src"):
            self._cur_script = []
        if tag == "title":
            self.in_title = True

    def handle_startendtag(self, tag, attrs):
        before = len(self._stat_stack)
        self.handle_starttag(tag, attrs)
        while len(self._stat_stack) > before:
            fin = self._stat_stack.pop()
            self.stat_items.append((fin["attrs"], "".join(fin["parts"]).strip()))
        if tag in ("script", "style", "noscript"):
            self.invisible_depth = max(0, self.invisible_depth - 1)
        if tag == "title":
            self.in_title = False

    def handle_endtag(self, tag):
        if self._stat_stack and self._stat_stack[-1]["tag"] == tag:
            fin = self._stat_stack.pop()
            self.stat_items.append((fin["attrs"], "".join(fin["parts"]).strip()))
        if tag == "title":
            self.in_title = False
        if tag in ("script", "style", "noscript") and self.invisible_depth > 0:
            self.invisible_depth -= 1
        if tag == "script" and self._cur_script is not None:
            self.script_inline_texts.append("".join(self._cur_script).strip())
            self._cur_script = None

    def handle_data(self, data):
        if self._stat_stack:
            self._stat_stack[-1]["parts"].append(data)
        if self.in_title:
            self.title_parts.append(data)
        if self._cur_script is not None:
            self._cur_script.append(data)
        if self.invisible_depth == 0 and not self.in_title:
            self.body_parts.append(data)

    @property
    def title_text(self):
        return "".join(self.title_parts).strip()

    @property
    def body_text(self):
        return re.sub(r"\s+", " ", "".join(self.body_parts)).strip()


def parse_html(text):
    p = Collector()
    p.feed(text)
    return p


def rewrite_links(raw_html, current_rel, lang, site, page_lookup):
    """Rewrite only <a href> spans to same-language page URLs; preserve other bytes."""
    offsets = [0]
    for line in raw_html.splitlines(True):
        offsets.append(offsets[-1] + len(line))
    is_404 = current_rel == "404.html"

    class ATagParser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=False)
            self.edits = []

        def handle_starttag(self, tag, attrs):
            if tag != "a":
                return
            ln, col = self.getpos()
            start = offsets[ln - 1] + col
            full = self.get_starttag_text()
            end = start + len(full)
            if "data-lang-choice=" in full or "data-lang-fixed" in full:
                return
            m = re.search(r"href\s*=\s*([\"'])(.*?)\1", full, re.S)
            if not m:
                return
            href = m.group(2)
            sp = urllib.parse.urlsplit(href)
            if not href or href.startswith(("#", "//")) or sp.scheme or sp.netloc:
                return
            path_part = urllib.parse.unquote(sp.path)
            if path_part.startswith("/"):
                prefix = site["base_path"].rstrip("/") + "/"
                if is_404 and path_part.startswith(prefix):
                    lookup = path_part[len(prefix):]
                else:
                    return
            else:
                base_dir = posixpath.dirname(current_rel) or ""
                lookup = posixpath.normpath(posixpath.join(base_dir, path_part))
            if lookup in ("", "."):
                lookup = "index.html"
            elif path_part.endswith("/"):
                lookup = lookup.rstrip("/") + "/index.html"
            entry = page_lookup.get(lookup)
            if entry is None or entry.get("noindex"):
                return
            dest_rel = entry["zh"] if lang == "zh" else page_en_rel(entry)
            if is_404:
                new_href = site["base_path"].rstrip("/") + "/" + dest_rel
            else:
                new_href = rel_href(current_rel, dest_rel)
            if sp.query:
                new_href += "?" + sp.query
            if sp.fragment:
                new_href += "#" + sp.fragment
            new_span = full[:m.start(2)] + new_href + full[m.end(2):]
            if new_span != full:
                self.edits.append((start, end, new_span))

    p = ATagParser()
    p.feed(raw_html)
    out = raw_html
    for start, end, new_span in reversed(p.edits):
        out = out[:start] + new_span + out[end:]
    return out


def lang_pair_html(site, page, lang, current_rel):
    if page.get("noindex"):
        zh_rel, en_rel = "index.html", en_rel_for("index.html")
    else:
        zh_rel, en_rel = page["zh"], page_en_rel(page)
    is_404 = current_rel == "404.html"
    zh_href = site["base_path"].rstrip("/") + "/" + zh_rel if is_404 else rel_href(current_rel, zh_rel)
    en_href = site["base_path"].rstrip("/") + "/" + en_rel if is_404 else rel_href(current_rel, en_rel)
    zc = " active lang-active" if lang == "zh" else ""
    ec = " active lang-active" if lang == "en" else ""
    zcur = ' aria-current="true"' if lang == "zh" else ""
    ecur = ' aria-current="true"' if lang == "en" else ""
    return ('<div class="lang-pair" role="group" aria-label="语言 / Language">'
            f'<a class="lang-opt{zc}" href="{esc(zh_href)}" data-lang-choice="zh"{zcur}>中</a>'
            f'<a class="lang-opt{ec}" href="{esc(en_href)}" data-lang-choice="en"{ecur}>EN</a></div>')


def render_page(site, page, lang, frag_raw, hero_raw, templates_cache):
    layout_name = page.get("layout", site["default_layout"])
    tmpl = templates_cache.setdefault(layout_name, (ROOT / "templates" / f"{layout_name}.html").read_text(encoding="utf-8"))
    zh_rel, en_rel = page["zh"], page_en_rel(page)
    current_rel = zh_rel if lang == "zh" else en_rel
    is_404 = bool(page.get("noindex"))

    def repl_auto_list(m):
        group = m.group(1)
        items = [p for p in site["pages"] if not p.get("noindex") and p.get("type") == "article"
                 and ((group == "all_articles") or (p.get("group", p.get("section")) == group))]
        items.sort(key=lambda p: p.get("order", 0), reverse=True)
        if not items:
            msg = "该栏目暂无已发布的 HTML 文章。" if lang == "zh" else "No HTML articles published in this section yet."
            return f'<div class="note">{msg}</div>'
        rows = []
        for item in items:
            t_rel = item["zh"] if lang == "zh" else page_en_rel(item)
            href = (site["base_path"].rstrip("/") + "/" + t_rel) if is_404 else rel_href(current_rel, t_rel)
            label = item.get("list_title_" + lang) or item["title_" + lang]
            rows.append(f'      <li><a class="title" href="{esc(href)}">{esc(label)}</a></li>')
        return '<ul class="post-list">\n' + "\n".join(rows) + "\n    </ul>"

    lookup = {}
    for p in site["pages"]:
        if p.get("noindex"):
            continue
        lookup[p["zh"]] = p
        lookup[page_en_rel(p)] = p
        if p["zh"].endswith("/index.html"):
            lookup[p["zh"][:-len("index.html")]] = p

    frag_lists = re.sub(r"<!--AUTO_LIST:([a-zA-Z0-9_-]+)-->", repl_auto_list, frag_raw)
    body = re.sub(r"<!--.*?-->", "", rewrite_links(frag_lists, current_rel, lang, site, lookup), flags=re.S)
    hero = re.sub(r"<!--.*?-->", "", rewrite_links(hero_raw, current_rel, lang, site, lookup), flags=re.S) if hero_raw else ""

    def css_tag(href):
        h = (site["base_path"].rstrip("/") + "/" + href.lstrip("/")) if is_404 else rel_href(current_rel, href)
        return f'<link rel="stylesheet" href="{esc(h)}">'

    css_list = page.get("css", site["default_css"])
    css_links = "\n  ".join(css_tag(h) for h in css_list)
    for f in page.get("fonts_css", []):
        css_links += f'\n  <link rel="stylesheet" href="{esc(f)}">'

    def asset_href(rel_path):
        return (site["base_path"].rstrip("/") + "/" + rel_path) if is_404 else rel_href(current_rel, rel_path)

    js_links = f'<script src="{esc(asset_href("assets/js/starfield.js"))}"></script>\n  <script src="{esc(asset_href("assets/js/site.js"))}"></script>'
    for extra_js in page.get("extra_js", []):
        js_links += f'\n  <script src="{esc(asset_href(extra_js))}"></script>'

    if is_404:
        head_meta = '<meta name="robots" content="noindex,follow">'
    else:
        canon = public_url(site, current_rel)
        u_zh, u_en = public_url(site, zh_rel), public_url(site, en_rel)
        og_type = "article" if page.get("type") == "article" else "website"
        loc, loc_alt = ("zh_CN", "en_US") if lang == "zh" else ("en_US", "zh_CN")
        parts = [
            f'<link rel="canonical" href="{esc(canon)}">',
            f'<link rel="alternate" hreflang="zh-CN" href="{esc(u_zh)}">',
            f'<link rel="alternate" hreflang="en" href="{esc(u_en)}">',
            f'<link rel="alternate" hreflang="x-default" href="{esc(u_zh)}">',
            f'<meta property="og:type" content="{og_type}">',
            f'<meta property="og:site_name" content="{esc(site["site_name"])}">',
            f'<meta property="og:title" content="{esc(page["title_" + lang])}">',
            f'<meta property="og:description" content="{esc(page["desc_" + lang])}">',
            f'<meta property="og:url" content="{esc(canon)}">',
            f'<meta property="og:locale" content="{loc}">',
            f'<meta property="og:locale:alternate" content="{loc_alt}">',
        ]
        if page.get("og_image"):
            parts.append(f'<meta property="og:image" content="{esc(public_url(site, page["og_image"]))}">')
        head_meta = "\n  ".join(parts)

    nav_items_html = []
    for n in site.get("nav", []):
        target_rel = n["target"] if lang == "zh" else (next((page_en_rel(p) for p in site["pages"] if p["zh"] == n["target"] and not p.get("noindex")), en_rel_for(n["target"])))
        href = (site["base_path"].rstrip("/") + "/" + target_rel) if is_404 else rel_href(current_rel, target_rel)
        active = (page.get("section") and page.get("section") == n.get("section")) or (n["target"] == page["zh"] and not n.get("section"))
        cls = ' class="active"' if active else ""
        item = f'<a{cls} href="{esc(href)}">{esc(n["label_" + lang])}</a>'
        if site.get("nav_wrap_li"):
            item = f"<li>{item}</li>"
        nav_items_html.append(item)

    brand_target = "index.html" if lang == "zh" else en_rel_for("index.html")
    brand_href = (site["base_path"].rstrip("/") + "/" + brand_target) if is_404 else rel_href(current_rel, brand_target)
    brand_inner = site.get("brand_inner_" + lang) or site["site_name"]
    chapters_html = "\n      ".join(
        f'<a href="{esc(c["anchor"])}">{esc(c["label_" + lang])}</a>'
        for c in page.get("chapters", [])
    )
    footer_inner = page.get("footer_" + lang) or site.get("footer_" + lang) or site.get("footer_zh", "")

    main_open = '<main class="container">' if layout_name == "layout-site" else '<main>'

    tokens = {
        "HTML_LANG": "zh-CN" if lang == "zh" else "en",
        "HTML_ATTRS": ' data-no-auto-lang="1"' if is_404 else "",
        "TITLE": esc(page["title_" + lang]),
        "DESC": esc(page["desc_" + lang]),
        "HEAD_META": head_meta,
        "PREPAINT": PREPAINT_JS,
        "CSS_LINKS": css_links,
        "THEME_SWITCH": theme_switch_html(lang),
        "LANG_PAIR": lang_pair_html(site, page, lang, current_rel),
        "NAV_ITEMS": "\n      ".join(nav_items_html),
        "CHAPTER_LINKS": chapters_html,
        "BRAND_HREF": esc(brand_href),
        "BRAND_INNER": brand_inner,
        "FOOTER_INNER": footer_inner,
        "MAIN": body,
        "MAIN_OPEN": main_open,
        "HERO": hero,
        "JS_LINKS": js_links,
    }
    out = TOKEN_RE.sub(lambda m: str(tokens.get(m.group(1), m.group(0))), tmpl)
    leftover = re.findall(r"@@[A-Z0-9_]+@@", out)
    if leftover:
        raise RuntimeError(f"unresolved template tokens: {leftover}")
    return out.replace("\r\n", "\n")


def build_outputs(site):
    templates_cache = {}
    files = {}
    for page in site["pages"]:
        for lang in page_langs(page):
            frag_rel = page.get(f"content_{lang}") or f"content/{page['key']}.{lang}.html"
            frag_raw = (ROOT / frag_rel).read_text(encoding="utf-8")
            hero_raw = None
            if page.get("has_hero"):
                hero_rel = f"content/{page['key']}.hero.{lang}.html"
                hero_raw = (ROOT / hero_rel).read_text(encoding="utf-8")
            out_rel = page["zh"] if lang == "zh" else page_en_rel(page)
            files[out_rel] = render_page(site, page, lang, frag_raw, hero_raw, templates_cache).encode("utf-8")

    urls_zh = sorted(public_url(site, p["zh"]) for p in site["pages"] if not p.get("noindex"))
    urls_en = sorted(public_url(site, page_en_rel(p)) for p in site["pages"] if not p.get("noindex"))
    sm_items = "\n".join(f"  <url><loc>{esc(u)}</loc></url>" for u in sorted(set(urls_zh + urls_en)))
    files["sitemap.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                            f"{sm_items}\n</urlset>\n").encode("utf-8")
    files["robots.txt"] = (f"User-agent: *\nAllow: /\nSitemap: {site['origin'].rstrip('/')}/{site['base_path'].strip('/')}/sitemap.xml\n").encode("utf-8")
    files[".nojekyll"] = b""

    for p in sorted((ROOT / "assets").rglob("*")):
        if p.is_file():
            rel = p.relative_to(ROOT).as_posix()
            files[rel] = p.read_bytes()
    return files


def atomic_write_dist(files):
    dist = (ROOT / "dist").resolve()
    if dist != ROOT.resolve() / "dist":
        raise RuntimeError(f"Unsafe dist path: {dist}")
    tmp = ROOT / f".dist-build-{os.getpid()}"
    old = ROOT / f".dist-old-{os.getpid()}"
    for d in (tmp, old):
        if d.exists():
            shutil.rmtree(d)
    for rel, data in sorted(files.items()):
        target = (tmp / rel).resolve()
        if tmp.resolve() not in target.parents:
            raise RuntimeError(f"Path traversal in output: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    try:
        if dist.exists():
            os.replace(dist, old)
        os.replace(tmp, dist)
        if old.exists():
            shutil.rmtree(old)
    except Exception:
        if not dist.exists() and old.exists():
            os.replace(old, dist)
        raise
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)


def check_files(site, files, check_dist_equality=True):
    errors = []
    pages = site["pages"]
    keys = [p["key"] for p in pages]
    if len(keys) != len(set(keys)):
        errors.append("manifest: duplicate page keys")
    zh_paths = [p["zh"] for p in pages]
    en_paths = [page_en_rel(p) for p in pages]
    all_out = zh_paths + en_paths
    if len(all_out) != len(set(all_out)):
        dup = sorted({x for x in all_out if all_out.count(x) > 1})
        errors.append(f"manifest: duplicate output paths: {dup}")
    canon_urls = [public_url(site, r) for r in all_out]
    if len(canon_urls) != len(set(canon_urls)):
        errors.append("manifest: multiple pages share the same canonical URL (e.g. foo.html vs foo/index.html)")
    for rel in all_out:
        pp = pathlib.PurePosixPath(rel)
        if pp.is_absolute() or ".." in pp.parts or rel.startswith("."):
            errors.append(f"manifest: unsafe output path {rel}")
    for rel in zh_paths:
        if rel.endswith(".en.html"):
            errors.append(f"manifest: zh path must not use .en.html suffix: {rel}")

    declared_groups = {p.get("group", p.get("section")) for p in pages} | {"all_articles", None}
    for p in pages:
        if p.get("noindex") and p["zh"] != "404.html":
            errors.append(f"page {p['key']}: only 404.html may set noindex")
        if not p.get("desc_zh") or (not p.get("noindex") and not p.get("desc_en")):
            errors.append(f"page {p['key']}: required meta description missing")
        for lang in page_langs(p):
            c_rel = p.get(f"content_{lang}") or f"content/{p['key']}.{lang}.html"
            f = (ROOT / c_rel).resolve()
            if ROOT not in f.parents or not f.exists():
                errors.append(f"page {p['key']}: missing fragment {c_rel}")
            else:
                fc = parse_html(f.read_text(encoding="utf-8"))
                for forbidden_tag in ("html", "head", "body", "main", "header", "nav", "footer", "script", "link", "meta", "title", "style"):
                    if fc.tag_counts.get(forbidden_tag):
                        errors.append(f"{c_rel}: fragment must be inner content only, contains <{forbidden_tag}> ({fc.tag_counts[forbidden_tag]})")
                if fc.data_attr_tags:
                    errors.append(f"{c_rel}: fragment has {fc.data_attr_tags} data-zh/data-en attributes (split into zh/en files)")
                for g in re.findall(r"<!--AUTO_LIST:([a-zA-Z0-9_-]+)-->", f.read_text(encoding="utf-8")):
                    if g not in declared_groups:
                        errors.append(f"{c_rel}: AUTO_LIST group {g!r} does not match any declared page group/section in site.json")
            if p.get("has_hero"):
                hf = ROOT / f"content/{p['key']}.hero.{lang}.html"
                if not hf.exists():
                    errors.append(f"page {p['key']}: missing hero fragment {hf.relative_to(ROOT)}")
                else:
                    hc = parse_html(hf.read_text(encoding="utf-8"))
                    if hc.tag_counts.get("header"):
                        errors.append(f"{hf.name}: hero fragment must be inner content only, contains <header>")

    declared_frags = set()
    for p in pages:
        for lang in page_langs(p):
            declared_frags.add((p.get(f"content_{lang}") or f"content/{p['key']}.{lang}.html").replace("\\", "/"))
            if p.get("has_hero"):
                declared_frags.add(f"content/{p['key']}.hero.{lang}.html")
    if (ROOT / "content").is_dir():
        on_disk = {x.relative_to(ROOT).as_posix() for x in (ROOT / "content").rglob("*") if x.is_file()}
        orphans = sorted(on_disk - declared_frags)
        if orphans:
            errors.append(f"content/: unregistered orphan fragment files: {orphans}")

    # asset whitelist & root cleanliness
    referenced_assets = set()
    for rel, data in files.items():
        if rel == ".nojekyll" or rel in ("sitemap.xml", "robots.txt") or rel.endswith(".html"):
            continue
        rel_clean = posixpath.normpath(rel)
        if rel.startswith(".") or "/." in rel:
            errors.append(f"assets/: hidden file publicly deployed: {rel}")
        if pathlib.PurePosixPath(rel).suffix.lower() not in ALLOWED_ASSET_EXT:
            errors.append(f"assets/: extension not in asset whitelist: {rel}")
    for pat_dir in (ROOT / "assets",):
        if pat_dir.is_dir():
            for f in pat_dir.rglob("*"):
                if f.is_file() and (f.suffix.lower() in FORBIDDEN_DIST_EXT or f.name.startswith(".")):
                    errors.append(f"assets/: forbidden source file present: {f.relative_to(ROOT)}")
    for f in ROOT.rglob("*.pdf"):
        if ".git" not in f.parts and "dist" not in f.parts:
            errors.append(f"repo source: .pdf file is not allowed anywhere in publish repo: {f.relative_to(ROOT)}")

    if check_dist_equality:
        dist = ROOT / "dist"
        if not dist.is_dir():
            errors.append("dist/: directory missing — run `python tools/site.py build` first")
        else:
            disk_files = {f.relative_to(dist).as_posix(): f.read_bytes() for f in dist.rglob("*") if f.is_file()}
            for rel in sorted(set(disk_files) - set(files)):
                errors.append(f"dist/: unexpected stale/orphan file: {rel}")
            for rel in sorted(set(files) - set(disk_files)):
                errors.append(f"dist/: missing generated file: {rel}")
            for rel in sorted(set(disk_files) & set(files)):
                if disk_files[rel] != files[rel]:
                    errors.append(f"dist/: {rel} differs from fresh build (run `python tools/site.py build`)")

    parsed = {rel: parse_html(data.decode("utf-8")) for rel, data in files.items() if rel.endswith(".html")}
    all_files = set(files.keys())

    # JS source hygiene: site.js and page extra_js must never inject HTML fragments
    js_to_scan = [ROOT / "assets/js/site.js"]
    for pd in pages:
        for ej in pd.get("extra_js", []):
            js_to_scan.append((ROOT / ej).resolve())
    for jp in js_to_scan:
        if jp.exists():
            sj = jp.read_text(encoding="utf-8")
            for bad in ("innerHTML", "insertAdjacentHTML", "document.write"):
                if bad in sj:
                    errors.append(f"{jp.relative_to(ROOT)}: forbidden runtime HTML injection primitive '{bad}'")

    page_by_out = {}
    for p in pages:
        page_by_out[p["zh"]] = p
        if not p.get("noindex"):
            page_by_out[page_en_rel(p)] = p
    zh_set, en_set = set(zh_paths), set(en_paths)

    for p_def in pages:
        rel_zh = p_def["zh"]
        rel_en = page_en_rel(p_def)
        if not p_def.get("noindex") and rel_zh in parsed and rel_en in parsed:
            ids_zh, ids_en = parsed[rel_zh].ids, parsed[rel_en].ids
            if ids_zh != ids_en:
                errors.append(f"{p_def['key']}: zh/en element id sets differ (only_zh={sorted(ids_zh-ids_en)[:8]}, only_en={sorted(ids_en-ids_zh)[:8]})")

    for page in pages:
        rels = [page["zh"]] if page.get("noindex") else [(page["zh"], "zh"), (page_en_rel(page), "en")]
        if page.get("noindex"):
            rels = [(page["zh"], "zh")]
        for item in rels:
            rel, lang = (item, "zh") if isinstance(item, str) else item
            if rel not in parsed:
                errors.append(f"{rel}: output HTML missing from build")
                continue
            pc = parsed[rel]
            is_404 = bool(page.get("noindex"))
            want_lang = "zh-CN" if lang == "zh" else "en"
            if pc.html_lang != want_lang:
                errors.append(f"{rel}: <html lang={pc.html_lang!r}> expected {want_lang!r}")
            if pc.title_text != page["title_" + lang]:
                errors.append(f"{rel}: <title> mismatch with manifest")
            if pc.data_attr_tags:
                errors.append(f"{rel}: contains {pc.data_attr_tags} data-zh/data-en attributes")
            if pc.main_count != 1 or pc.tag_counts.get("nav", 0) != 1 or pc.tag_counts.get("footer", 0) != 1:
                errors.append(f"{rel}: landmark counts invalid (main={pc.main_count}, nav={pc.tag_counts.get('nav',0)}, footer={pc.tag_counts.get('footer',0)})")
            if pc.dup_ids:
                errors.append(f"{rel}: duplicate ids {sorted(pc.dup_ids)}")
            non_empty_inline = [t for t in pc.script_inline_texts if t]
            if non_empty_inline != [PREPAINT_JS]:
                errors.append(f"{rel}: inline scripts must be exactly 1 prepaint block (found {len(non_empty_inline)})")
            metas = [d for t, d, _, _ in pc.tags if t == "meta"]
            links = [d for t, d, _, _ in pc.tags if t == "link"]
            descs = [m.get("content", "") for m in metas if m.get("name") == "description"]
            if not descs or not descs[0].strip():
                errors.append(f"{rel}: missing meta description")

            theme_vals = [d.get("data-set-theme") for t, d, _, _ in pc.tags if d.get("data-set-theme")]
            if sorted(theme_vals) != ["auto", "dark", "light"]:
                errors.append(f"{rel}: theme switch buttons must be auto/light/dark, got {theme_vals}")
            th_pos = next((i for i, (t, d, _, _) in enumerate(pc.tags) if d.get("data-set-theme") == "auto"), None)
            lp_pos = next((i for i, (t, d, _, _) in enumerate(pc.tags) if d.get("data-lang-choice")), None)
            if th_pos is None or lp_pos is None or th_pos >= lp_pos:
                errors.append(f"{rel}: theme switch missing or not before language pair")

            lc = {d.get("data-lang-choice"): d.get("href", "") for t, d, _, _ in pc.tags if d.get("data-lang-choice")}
            if not is_404:
                for l_key, dest_rel in (("zh", page["zh"]), ("en", page_en_rel(page))):
                    if l_key not in lc:
                        errors.append(f"{rel}: missing data-lang-choice={l_key} link")
                    elif resolve_href_and_frag(rel, lc[l_key], site)[0] != dest_rel:
                        errors.append(f"{rel}: lang-pair {l_key} points to {lc[l_key]}, expected {dest_rel}")
                canon = [l.get("href") for l in links if l.get("rel") == "canonical"]
                if canon != [public_url(site, rel)]:
                    errors.append(f"{rel}: canonical {canon} != {public_url(site, rel)}")
                alt_map = {l.get("hreflang"): l.get("href") for l in links if l.get("rel") == "alternate"}
                if alt_map.get("zh-CN") != public_url(site, page["zh"]) or alt_map.get("en") != public_url(site, page_en_rel(page)) or alt_map.get("x-default") != public_url(site, page["zh"]):
                    errors.append(f"{rel}: hreflang set mismatch")
                og_props = {m.get("property") for m in metas if m.get("property")}
                missing_og = {"og:title", "og:description", "og:url", "og:type"} - og_props
                if missing_og:
                    errors.append(f"{rel}: missing OG tags {sorted(missing_og)}")
            else:
                robots_meta = [m.get("content", "") for m in metas if m.get("name") == "robots"]
                if not robots_meta or "noindex" not in robots_meta[0]:
                    errors.append(f"{rel}: 404 must have noindex robots meta")

            sf_src = [t for t, d, _, _ in pc.tags if t == "script" and d.get("src") and "starfield.js" in d["src"]]
            if len(sf_src) != 1:
                errors.append(f"{rel}: starfield.js script tags count = {len(sf_src)} (expected 1)")
            if site.get("footer_signature") and site["footer_signature"] not in pc.body_text:
                errors.append(f"{rel}: missing exact footer signature in visible text")
            for a_st, inner_s in pc.stat_items:
                raw_t = a_st.get("data-target")
                if raw_t is None:
                    continue
                try:
                    raw_clean = raw_t.replace(",", "").strip()
                    suffix_s = a_st.get("data-suffix") or ""
                    dm = a_st.get("data-dec")
                    dec_s = int(dm) if dm is not None else (len(raw_clean.split(".")[1]) if "." in raw_clean else 0)
                    if dec_s < 0 or dec_s > 8:
                        raise ValueError("data-dec out of range 0..8")
                    expected_s = f"{float(raw_clean):.{dec_s}f}{suffix_s}"
                except ValueError as ve:
                    errors.append(f"{rel}: invalid .stat-num data-target/data-dec {raw_t!r} ({ve})")
                    continue
                if inner_s != expected_s:
                    errors.append(f"{rel}: .stat-num static text {inner_s!r} != target-formatted {expected_s!r}")
            raw_html_txt = files[rel].decode("utf-8")
            for pat in site.get("forbidden_public_regex", []):
                if re.search(pat, pc.body_text) or re.search(pat, raw_html_txt):
                    errors.append(f"{rel}: forbidden public text pattern matched (visible text, HTML comment, or attribute): {pat}")
            for js_or_css_rel, js_or_css_data in files.items():
                if js_or_css_rel.endswith((".js", ".css")):
                    js_css_txt = js_or_css_data.decode("utf-8", errors="replace")
                    for pat in site.get("forbidden_public_regex", []):
                        if re.search(pat, js_css_txt):
                            errors.append(f"{js_or_css_rel}: forbidden public pattern matched in script/style: {pat}")

            # links & cross-language integrity
            prefix = site["base_path"].rstrip("/") + "/"
            for t_tag, d, _, _ in pc.tags:
                for attr in ("href", "src", "poster"):
                    u = d.get(attr)
                    if not u or u.startswith(("http://", "https://", "mailto:", "tel:", "data:", "//")):
                        continue
                    if u.startswith("/"):
                        if not is_404 or not u.startswith(prefix):
                            errors.append(f"{rel}: root-relative {attr} forbidden on project Pages: {u}")
                            continue
                    target, frag = resolve_href_and_frag(rel, u, site)
                    if target not in all_files:
                        errors.append(f"{rel}: dead local {attr}={u!r} -> missing {target}")
                        continue
                    if not target.endswith(".html"):
                        referenced_assets.add(target)
                    if frag and target.endswith(".html") and target in parsed and frag not in parsed[target].ids:
                        errors.append(f"{rel}: missing anchor #{frag} in {target}")
                if "srcset" in d:
                    for part in d["srcset"].split(","):
                        u = part.strip().split(" ")[0]
                        if u and not u.startswith(("http", "data:")) and resolve_href_and_frag(rel, u, site)[0] not in all_files:
                            errors.append(f"{rel}: dead srcset asset {u}")
                choice = d.get("data-lang-choice")
                u = d.get("href")
                if t_tag == "a" and "brand" in (d.get("class") or "").split() and u:
                    b_tgt = "index.html" if lang == "zh" else en_rel_for("index.html")
                    if resolve_href_and_frag(rel, u, site)[0] != b_tgt:
                        errors.append(f"{rel}: .brand anchor must point to current language home {b_tgt}: {u}")
                if t_tag == "a" and d.get("data-lang-fixed") and u:
                    tgt_f = resolve_href_and_frag(rel, u, site)[0]
                    if choice or tgt_f in zh_set or tgt_f in en_set or tgt_f.endswith(".html"):
                        errors.append(f"{rel}: data-lang-fixed may only be used on non-page targets (no HTML page targets): {u}")
                if choice in ("zh", "en") and u and not u.startswith(("http://", "https://")):
                    tgt = resolve_href_and_frag(rel, u, site)[0]
                    if choice == "zh" and tgt not in zh_set and tgt != "404.html":
                        errors.append(f"{rel}: data-lang-choice=zh link does not lead to zh page: {u}")
                    if choice == "en" and tgt not in en_set:
                        errors.append(f"{rel}: data-lang-choice=en link does not lead to en page: {u}")
                if t_tag == "a" and not choice and not d.get("data-lang-fixed") and u and not u.startswith(("#", "http://", "https://", "mailto:", "tel:", "data:", "//")):
                    tgt = resolve_href_and_frag(rel, u, site)[0]
                    if tgt.endswith(".html"):
                        if lang == "zh" and tgt not in zh_set:
                            errors.append(f"{rel}: zh page links to non-zh HTML {u} without data-lang-choice")
                        if lang == "en" and tgt not in en_set:
                            errors.append(f"{rel}: en page links to non-en HTML {u} without data-lang-choice")

            for c in page.get("chapters", []):
                if c["anchor"].lstrip("#") not in pc.ids:
                    errors.append(f"{rel}: chapter anchor {c['anchor']} not found")

    # shared-control guard: site css files must never restyle kit control selectors (kit.css is the only owner)
    kit_ctl_sel = re.compile(r"(^|[}\s,>+~])(\.nav-tools|\.theme-switch|\.theme-btn|\.lang-pair|\.lang-opt)(?![\w-])")
    for rel in sorted(all_files):
        if not rel.endswith(".css") or rel == "assets/css/kit.css":
            continue
        css_wo_comments = re.sub(r"/\*.*?\*/", "", files[rel].decode("utf-8", errors="replace"), flags=re.S)
        if kit_ctl_sel.search(css_wo_comments):
            errors.append(f"{rel}: site css must not restyle shared kit control selectors (.nav-tools/.theme-switch/.theme-btn/.lang-pair/.lang-opt); extend kit.css in the master instead")

    # sitemap & robots
    expected_urls = {public_url(site, p["zh"]) for p in pages if not p.get("noindex")}
    expected_urls |= {public_url(site, page_en_rel(p)) for p in pages if not p.get("noindex")}
    locs = set(re.findall(r"<loc>(.*?)</loc>", files.get("sitemap.xml", b"").decode("utf-8")))
    if locs != expected_urls:
        errors.append(f"sitemap.xml URL set mismatch with manifest ({len(locs ^ expected_urls)} diff)")
    robots = files.get("robots.txt", b"").decode("utf-8")
    want_sm = f"{site['origin'].rstrip('/')}/{site['base_path'].strip('/')}/sitemap.xml"
    if f"Sitemap: {want_sm}" not in robots:
        errors.append("robots.txt missing exact Sitemap line")

    # CSS local urls + root-relative ban + no global :root pollution when combined
    for rel, data in sorted(files.items()):
        if not rel.endswith(".css"):
            continue
        css_text = data.decode("utf-8")
        for m in re.finditer(r"url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)", css_text):
            u = m.group(1).strip()
            if not u or u.startswith(("data:", "http://", "https://", "#")):
                continue
            if u.startswith("/"):
                errors.append(f"{rel}: CSS url() must not be root-relative: {u}")
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), u.split("#")[0]))
            if target not in all_files:
                errors.append(f"{rel}: CSS url() points to missing file: {u} -> {target}")
            else:
                referenced_assets.add(target)

    # orphan assets gate (reserved_assets explicitly exempted)
    reserved = set(site.get("reserved_assets", []))
    for rel in all_files:
        if rel.startswith("assets/") and not rel.endswith(".html") and rel not in referenced_assets and rel not in reserved:
            errors.append(f"assets/: file is never referenced by any page/CSS and not in reserved_assets: {rel}")

    # nav manifest targets
    known_zh = {p["zh"] for p in pages}
    for n in site.get("nav", []):
        if n["target"] not in known_zh:
            errors.append(f"site.json nav item target {n['target']} is not a declared zh page")

    # CI workflow & .gitignore structural guards (prevent accidental root-tree upload or deploy-before-check)
    wf_path = ROOT / ".github/workflows/pages.yml"
    if not wf_path.exists():
        errors.append(".github/workflows/pages.yml missing")
    else:
        wf = wf_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if wf != CANONICAL_PAGES_YML:
            errors.append("workflow pages.yml does not match canonical pinned-SHA build->check->upload('./dist')->deploy template")
    gi_path = ROOT / ".gitignore"
    if not gi_path.exists() or not any(line.strip().strip("/") == "dist" for line in gi_path.read_text(encoding="utf-8").splitlines()):
        errors.append(".gitignore must ignore dist/")

    return sorted(set(errors))


def resolve_href_and_frag(current_rel, href, site):
    sp = urllib.parse.urlsplit(href)
    path_part = urllib.parse.unquote(sp.path)
    if not path_part:
        return current_rel, sp.fragment
    if path_part.startswith("/"):
        prefix = site["base_path"].rstrip("/") + "/"
        lookup = path_part[len(prefix):] if path_part.startswith(prefix) else path_part.lstrip("/")
    else:
        lookup = posixpath.normpath(posixpath.join(posixpath.dirname(current_rel) or ".", path_part))
    if lookup in ("", "."):
        lookup = "index.html"
    elif path_part.endswith("/"):
        lookup = lookup.rstrip("/") + "/index.html"
    return lookup, sp.fragment


# ---------------- Git, ship, revert, live verification ----------------

class GitError(Exception):
    pass


def git(args, check=True, timeout=120):
    try:
        r = subprocess.run(["git"] + args, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise GitError(f"git {' '.join(args[:4])} timed out after {timeout}s")
    if check and r.returncode != 0:
        raise GitError(f"git {' '.join(args[:4])} failed (rc={r.returncode}): {r.stderr.strip() or r.stdout.strip()}")
    return r


def gh_api(endpoint, method="GET", timeout=30):
    """Use gh CLI when available; fall back to unauthenticated public GitHub REST API."""
    try:
        r = subprocess.run(["gh", "api", "-X", method, endpoint], cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        if r.returncode == 0 and r.stdout.strip():
            return json.loads(r.stdout)
    except Exception:
        pass
    url = endpoint if endpoint.startswith("http") else "https://api.github.com/" + endpoint.lstrip("/")
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "astral-site-tool"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


SECRET_NAME_RE = re.compile(r"(^|/)(id_ed25519|id_rsa|.*\.pem|.*\.ppk|\.env(\..*)?|api[_-]?key.*\.md|github-recovery-codes.*\.md)$", re.I)
ALLOWED_SHIP_ROOT_FILES = {"site.json", "AGENTS.md", "README.md", ".gitattributes", ".gitignore", "kit.lock.json"}
ALLOWED_SHIP_PREFIXES = ("content/", "templates/", "assets/", "tools/", ".github/")
ALLOWED_SHIP_TOP_DIRS = {"content", "templates", "assets", "tools", ".github"}
ALLOWED_SHIP_MD = {"AGENTS.md", "README.md", ".github/OPS.md"}


def repo_safety_scan():
    errs = []
    for p in ROOT.rglob("*"):
        if not p.is_file() or ".git" in p.parts or "dist" in p.parts:
            continue
        rel = p.relative_to(ROOT).as_posix()
        if SECRET_NAME_RE.search(rel):
            errs.append(f"repository source contains secret-named file: {rel}")
        if p.suffix.lower() == ".pdf":
            errs.append(f"repository source contains forbidden PDF: {rel}")
        if p.suffix.lower() in (".pem", ".key") or p.name.startswith("id_ed25519"):
            errs.append(f"repository source contains key file: {rel}")
    return errs


def verify_repo_context(site, require_clean=False):
    errs = []
    top = pathlib.Path(git(["rev-parse", "--show-toplevel"]).stdout.strip()).resolve()
    if top != ROOT.resolve():
        errs.append(f"git toplevel {top} != script repo root {ROOT} (refusing to touch outer/foreign repo)")
        return errs
    origin_url = git(["remote", "get-url", "origin"]).stdout.strip()
    expected_url = site.get("expected_origin_ssh")
    if expected_url and origin_url != expected_url:
        errs.append(f"origin URL {origin_url!r} != expected {expected_url!r}")
    remotes = [r.strip() for r in git(["remote"]).stdout.splitlines() if r.strip()]
    extra_remotes = [r for r in remotes if r != "origin"]
    if extra_remotes:
        errs.append(f"unexpected extra git remotes: {extra_remotes}")
    raw_origin = git(["config", "--get", "remote.origin.url"], check=False).stdout.strip()
    if expected_url and raw_origin != expected_url:
        errs.append(f"raw remote.origin.url {raw_origin!r} != expected {expected_url!r}")
    push_url_resolved = git(["remote", "get-url", "--push", "origin"], check=False).stdout.strip()
    if expected_url and push_url_resolved != expected_url:
        errs.append(f"effective push URL {push_url_resolved!r} != expected {expected_url!r}")
    local_url_cfg = git(["config", "--local", "--get-regexp", r"^url\..*\.(insteadof|pushinsteadof)$"], check=False).stdout.strip()
    if local_url_cfg:
        errs.append("local .git/config defines url.* insteadOf/pushInsteadOf rewrite rules")
    push_url = git(["config", "--get", "remote.origin.pushurl"], check=False).stdout.strip()
    if push_url and expected_url and push_url != expected_url:
        errs.append(f"remote.origin.pushurl override detected: {push_url}")
    branch = git(["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    if branch != "main":
        errs.append(f"current branch is {branch!r}, expected main")
    return errs


def wait_for_actions_and_live(site, sha, timeout_sec):
    repo = site["expected_repo"]
    deadline = time.time() + timeout_sec
    run = None
    print(f"[ship] waiting for GitHub Actions run with head_sha={sha[:12]} ...")
    while time.time() < deadline:
        data = gh_api(f"repos/{repo}/actions/workflows/pages.yml/runs?head_sha={sha}&per_page=10")
        runs = [r for r in data.get("workflow_runs", []) if r.get("head_sha") == sha and r.get("event") in ("push", "workflow_dispatch")]
        if runs:
            run = runs[0]
            if run.get("status") == "completed":
                break
        time.sleep(10)
    if not run or run.get("status") != "completed":
        print(f"[ship] TIMEOUT: commit {sha} not deployed within {timeout_sec}s (online remains last green deployment)")
        return 1
    if run.get("conclusion") != "success":
        print(f"[ship] ACTIONS RUN NOT GREEN: conclusion={run.get('conclusion')} url={run.get('html_url')} (online remains last green deployment)")
        return 1
    print(f"[ship] Actions run green: {run.get('html_url')}")
    # give CDN a short moment then verify live URLs
    time.sleep(5)
    live_errs = verify_live_http(site, sha)
    if live_errs:
        for e in live_errs[:20]:
            print("  LIVE-VERIFY ERR:", e)
        return 1
    print(f"[ship] LIVE VERIFIED: commit {sha[:12]} is deployed, public HTML 200, non-site repo files 404")
    return 0


def http_status(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 astral-site-verify"})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                return resp.status, body
        except urllib.error.HTTPError as e:
            try:
                return e.code, e.read()
            except Exception:
                return e.code, b""
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = e
            if attempt < 3:
                time.sleep(1.5 * (attempt + 1))
    raise last


def verify_live_legacy(site, expected_sha=None):
    if expected_sha:
        repo = site["expected_repo"]
        try:
            deps = gh_api(f"repos/{repo}/deployments?environment=github-pages&sha={expected_sha}&per_page=5")
            if not deps:
                return [f"no GitHub Pages deployment record found for commit {expected_sha}"]
        except Exception as e:
            print(f"[verify-live] note: deployment API query unavailable ({e}); verifying via HTTP content")
    base = site["origin"].rstrip("/") + site["base_path"].rstrip("/")
    lg = site["_legacy"]
    errs = []
    for rel in lg["pages"]:
        u = legacy_public_url(base, rel)
        st, body = http_status(u)
        if st != 200:
            errs.append(f"expected 200 got {st}: {u}")
        elif sha256_bytes(body) != lg["files"][rel]:
            errs.append(f"content parity mismatch (served bytes sha256 != legacy.json) — soft 404 or rewritten page: {u}")
    for rel in lg["assets"]:
        u = base + "/" + urllib.parse.quote(rel)
        st, body = http_status(u)
        if st != 200:
            errs.append(f"expected 200 for published asset, got {st}: {u}")
        elif sha256_bytes(body) != lg["files"][rel]:
            errs.append(f"asset content parity mismatch (served bytes sha256 != legacy.json): {u}")
    st404, _ = http_status(base + "/this-page-must-not-exist-404-probe.html")
    if st404 != 404:
        errs.append(f"expected 404 for nonexistent page, got {st404}")
    for forbidden in ("README.md", "AGENTS.md", ".gitignore", ".gitattributes", ".github/PUBLISHING.md",
                      ".github/OPS.md", "tools/site.py", "legacy.json", "kit.lock.json", "site.json"):
        st, _ = http_status(base + "/" + forbidden)
        if st != 404:
            errs.append(f"LEAK: {forbidden} is publicly reachable with HTTP {st} (expected 404)")
    return errs


def verify_live_http(site, expected_sha=None):
    if site.get("_legacy") is not None:
        return verify_live_legacy(site, expected_sha)
    if expected_sha:
        repo = site["expected_repo"]
        try:
            deps = gh_api(f"repos/{repo}/deployments?environment=github-pages&sha={expected_sha}&per_page=5")
            if not deps:
                return [f"no GitHub Pages deployment record found for commit {expected_sha}"]
        except Exception as e:
            print(f"[verify-live] note: deployment API query unavailable ({e}); verifying via HTTP content")

    base = site["origin"].rstrip("/") + site["base_path"].rstrip("/")
    errs = []
    non_404_pages = [p for p in site["pages"] if not p.get("noindex")]
    sample = non_404_pages
    for p in sample:
        for lang, rel in (("zh", p["zh"]), ("en", page_en_rel(p))):
            u = public_url(site, rel)
            st, body = http_status(u)
            if st != 200:
                errs.append(f"expected 200 got {st}: {u}")
                continue
            text = body.decode("utf-8", errors="replace")
            if 'data-no-auto-lang' in text and p["zh"] != "404.html":
                errs.append(f"unexpected no-auto-lang on live page: {u}")
    # 404 status behavior
    st404, _ = http_status(base + "/this-page-must-not-exist-404-probe.html")
    if st404 != 404:
        errs.append(f"expected 404 for nonexistent page, got {st404}")
    # every published non-HTML asset (CSS/JS/images/fonts/sitemap/robots) must return 200 live
    dist_dir = ROOT / "dist"
    if dist_dir.exists():
        for fp in sorted(dist_dir.rglob("*")):
            if fp.is_file() and not fp.name.endswith(".html") and fp.name != ".nojekyll":
                rel_a = fp.relative_to(dist_dir).as_posix()
                u_a = base + "/" + urllib.parse.quote(rel_a)
                st_a, _ = http_status(u_a)
                if st_a != 200:
                    errs.append(f"expected 200 for published asset, got {st_a}: {u_a}")
    for extra_u in site.get("required_live_urls", []):
        st_e, _ = http_status(extra_u)
        if st_e != 200:
            errs.append(f"required_live_urls entry returned {st_e}: {extra_u}")
    # repo/internal files must not be public
    for forbidden in ("README.md", "AGENTS.md", ".github/PUBLISHING.md", ".github/OPS.md", "site.json",
                      "content/home.zh.html", "tools/site.py", "templates/layout-site.html",
                      "kit.lock.json", "legacy.json"):
        st, _ = http_status(base + "/" + forbidden)
        if st != 404:
            errs.append(f"LEAK: {forbidden} is publicly reachable with HTTP {st} (expected 404)")
    return errs


def build_outputs_legacy(site):
    """Release 0 (等价迁移): publish the recorded legacy files byte-for-byte, nothing else."""
    lg = site["_legacy"]
    files = {}
    for rel, want in sorted(lg["files"].items()):
        p = (ROOT / rel).resolve()
        if ROOT.resolve() not in p.parents or not p.is_file():
            raise RuntimeError(f"legacy file missing or unsafe: {rel}")
        data = p.read_bytes()
        if sha256_bytes(data) != want:
            raise RuntimeError(f"legacy file changed vs legacy.json sha256: {rel}")
        files[rel] = data
    files[".nojekyll"] = b""
    return files


def legacy_public_url(base, rel):
    if rel == "index.html":
        return base + "/"
    if rel.endswith("/index.html"):
        return base + "/" + rel[:-len("index.html")]
    return base + "/" + urllib.parse.quote(rel)


def check_legacy_files(site, files, check_dist_equality=True):
    errors = []
    lg = site["_legacy"]
    allowed_ext = ALLOWED_ASSET_EXT | {".html", ".xml"}
    for rel in lg["files"]:
        pp = pathlib.PurePosixPath(rel)
        if pp.is_absolute() or ".." in pp.parts:
            errors.append(f"legacy.json unsafe path: {rel}")
        if any(part.startswith(".") for part in pp.parts):
            errors.append(f"legacy.json hidden file not allowed: {rel}")
        if pp.suffix.lower() not in allowed_ext:
            errors.append(f"legacy.json file type not publishable: {rel}")
    for rel in lg["pages"]:
        if rel not in lg["files"] or not rel.endswith(".html"):
            errors.append(f"legacy.json pages entry invalid: {rel}")
    for rel in lg["assets"]:
        if rel not in lg["files"] or rel.endswith(".html"):
            errors.append(f"legacy.json assets entry invalid: {rel}")
    for rel in files:
        if rel.startswith(".github/") or rel in (".gitignore", ".gitattributes", "README.md", "AGENTS.md"):
            errors.append(f"release0 dist must not include repo metadata: {rel}")
    wf_path = ROOT / ".github/workflows/pages.yml"
    if not wf_path.exists():
        errors.append(".github/workflows/pages.yml missing")
    else:
        wf = wf_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if wf != CANONICAL_PAGES_YML:
            errors.append("workflow pages.yml does not match canonical pinned-SHA build->check->upload('./dist')->deploy template")
    gi_path = ROOT / ".gitignore"
    if not gi_path.exists() or not any(line.strip().strip("/") == "dist" for line in gi_path.read_text(encoding="utf-8").splitlines()):
        errors.append(".gitignore must ignore dist/")
    if check_dist_equality:
        dist = ROOT / "dist"
        if not dist.is_dir():
            errors.append("dist/: directory missing — run `python tools/site.py build` first")
        else:
            disk_files = {f.relative_to(dist).as_posix(): f.read_bytes() for f in dist.rglob("*") if f.is_file()}
            for rel in sorted(set(disk_files) - set(files)):
                errors.append(f"dist/: unexpected stale/orphan file: {rel}")
            for rel in sorted(set(files) - set(disk_files)):
                errors.append(f"dist/: missing generated file: {rel}")
            for rel in sorted(set(disk_files) & set(files)):
                if disk_files[rel] != files[rel]:
                    errors.append(f"dist/: {rel} differs from fresh build (run `python tools/site.py build`)")
    return errors


def cmd_build():
    site = load_site()
    if site.get("_legacy") is not None:
        try:
            files = build_outputs_legacy(site)
        except RuntimeError as e:
            print(f"BUILD REJECTED by gate (1 error(s)); existing dist/ left untouched:\n  01. {e}")
            return 1
        errs = check_legacy_files(site, files, check_dist_equality=False) + repo_safety_scan() + kit_lock_errors(require_shared=False)
        mode_note = " [release0 legacy passthrough]"
    else:
        files = build_outputs(site)
        errs = check_files(site, files, check_dist_equality=False) + repo_safety_scan() + kit_lock_errors(require_shared=True)
        mode_note = ""
    if errs:
        errs = sorted(set(errs))
        print(f"BUILD REJECTED by gate ({len(errs)} error(s)); existing dist/ left untouched:")
        for i, e in enumerate(errs, 1):
            print(f"  {i:02d}. {e}")
        return 1
    atomic_write_dist(files)
    n_html = sum(1 for k in files if k.endswith(".html"))
    print(f"BUILD PASSED{mode_note} -> dist/ atomically updated ({len(files)} files, {n_html} HTML)")
    return 0


def cmd_check():
    site = load_site()
    if site.get("_legacy") is not None:
        try:
            files = build_outputs_legacy(site)
        except RuntimeError as e:
            print(f"CHECK FAILED (1 error(s)):\n  01. {e}")
            return 1
        errs = check_legacy_files(site, files, check_dist_equality=True) + repo_safety_scan() + kit_lock_errors(require_shared=False)
        note = " [release0 legacy passthrough: legacy pages + assets byte-identical, dist == fresh legacy build]"
    else:
        files = build_outputs(site)
        errs = check_files(site, files, check_dist_equality=True) + repo_safety_scan() + kit_lock_errors(require_shared=True)
        note = ": dist/ clean, deterministic, all manifest/link/i18n/SEO/controls/security gates satisfied"
    if errs:
        errs = sorted(set(errs))
        print(f"CHECK FAILED ({len(errs)} error(s)):")
        for i, e in enumerate(errs, 1):
            print(f"  {i:02d}. {e}")
        return 1
    print("CHECK PASSED" + note)
    return 0


def _validate_one_ship_file(s):
    if s.startswith(".git/") or s == ".git" or s in (".gitignore", ".gitattributes"):
        return None if s in ALLOWED_SHIP_ROOT_FILES else f"ship path touches .git internals: {s}"
    if SECRET_NAME_RE.search(s) or s.endswith((".pdf", ".pem", ".key", ".pyc")) or "__pycache__" in s.split("/"):
        return f"ship path is forbidden secret/PDF/key/cache file: {s}"
    if s.endswith(".md") and s not in ALLOWED_SHIP_MD:
        return f"ship path .md not in allowed publishing docs: {s}"
    if s not in ALLOWED_SHIP_ROOT_FILES and not s.startswith(ALLOWED_SHIP_PREFIXES):
        return f"ship path not in allowed publish paths: {s}"
    return None


def validate_ship_paths(paths):
    errs = []
    if not paths:
        return [], ["ship requires explicit paths (no implicit `git add -A`)"]
    candidates = []
    for raw in paths:
        s = raw.replace("\\", "/")
        while s.startswith("./"):
            s = s[2:]
        s = s.rstrip("/")
        if s.startswith("/") or re.match(r"^[A-Za-z]:", s):
            errs.append(f"ship path must be repo-relative, not absolute: {raw}")
            continue
        p = pathlib.PurePosixPath(s)
        if ".." in p.parts or not s or s == ".":
            errs.append(f"ship path has traversal or empty component: {raw}")
            continue
        full = (ROOT / s).resolve()
        if ROOT.resolve() not in full.parents:
            errs.append(f"ship path escapes repo root: {raw}")
            continue
        if full.is_dir():
            if s not in ALLOWED_SHIP_TOP_DIRS and not s.startswith(ALLOWED_SHIP_PREFIXES):
                errs.append(f"ship directory not in allowed publish paths: {s}")
                continue
            for child in sorted(full.rglob("*")):
                if child.is_file():
                    candidates.append(child.relative_to(ROOT).as_posix())
        else:
            candidates.append(s)
    norm = sorted(set(candidates))
    for cs in norm:
        e = _validate_one_ship_file(cs)
        if e:
            errs.append(e)
    return norm, sorted(set(errs))


def cmd_ship(args):
    site = load_site()
    if site.get("_legacy") is not None:
        print("SHIP REJECTED: repo is in release0 legacy passthrough mode — commit/push via git directly until release1 lands")
        return 1
    paths_norm, path_errs = validate_ship_paths(args.paths)
    ctx_errs = verify_repo_context(site)
    if path_errs or ctx_errs:
        for e in path_errs + ctx_errs:
            print("SHIP REJECTED:", e)
        return 1
    staged_existing = [x for x in git(["diff", "--cached", "--name-only"]).stdout.splitlines() if x.strip()]
    if staged_existing:
        print("SHIP REJECTED: index already has pre-staged files (refusing to mix with unrelated staged changes):", staged_existing)
        return 1
    # working-tree dirty/untracked files outside explicit ship paths would make checked tree != commit tree
    porcelain = git(["status", "--porcelain", "-z", "--untracked-files=all"]).stdout.split("\0")
    dirty = []
    k = 0
    while k < len(porcelain):
        ent = porcelain[k]
        if not ent:
            k += 1
            continue
        xy, pth = ent[:2], ent[3:]
        dirty.append(pth)
        if "R" in xy or "C" in xy:
            k += 2
        else:
            k += 1
    allowed_set = set(paths_norm)
    outside = sorted({p for p in dirty if p not in allowed_set})
    if outside:
        print("SHIP REJECTED: working tree has modified/untracked paths outside explicit ship paths (checked tree must equal commit tree):", outside[:12])
        return 1
    if not args.yes:
        print("DRY-RUN plan (re-run with --yes to execute):")
        print("  repo root:", ROOT)
        print("  files to stage & commit:", paths_norm)
        print("  message:", args.message)
        rc = cmd_build()
        if rc != 0:
            return rc
        return cmd_check()

    rc = cmd_build()
    if rc != 0:
        return rc
    rc = cmd_check()
    if rc != 0:
        return rc

    git(["fetch", "origin", "main"])
    if git(["rev-parse", "HEAD"]).stdout.strip() != git(["rev-parse", "origin/main"]).stdout.strip():
        print("SHIP REJECTED: local HEAD != origin/main (unpushed local commits or behind/diverged); refusing to piggyback-push or push stale base")
        return 1
    git(["add", "--"] + paths_norm)
    staged = [x for x in git(["diff", "--cached", "--name-only"]).stdout.splitlines() if x.strip()]
    if not staged and git(["rev-list", "--count", "origin/main..HEAD"]).stdout.strip() == "0":
        print("SHIP: nothing to publish (working tree clean relative to origin/main)")
        return 0
    for s in staged:
        if SECRET_NAME_RE.search(s) or s.endswith(".pdf"):
            print("SHIP REJECTED: forbidden staged file:", s)
            return 1
    # scan staged content for private keys
    if staged:
        diff_txt = git(["diff", "--cached", "--"]).stdout
        if "PRIVATE KEY-----" in diff_txt:
            print("SHIP REJECTED: private key material detected in staged diff")
            return 1

    ahead_before = int(git(["rev-list", "--count", "origin/main..HEAD"]).stdout.strip() or "0")
    if staged:
        git(["commit", "-m", args.message])
    ahead_after = int(git(["rev-list", "--count", "origin/main..HEAD"]).stdout.strip() or "0")
    if ahead_after - ahead_before != (1 if staged else 0):
        print(f"SHIP REJECTED: unexpected commit count delta {ahead_after - ahead_before}")
        return 1
    if git(["status", "--porcelain", "--untracked-files=all"]).stdout.strip():
        print("SHIP REJECTED: post-commit working tree is not clean (refusing to push partially committed tree)")
        return 1
    sha = git(["rev-parse", "HEAD"]).stdout.strip()
    git(["push", "origin", "main"])
    print(f"[ship] pushed main commit {sha}")
    return wait_for_actions_and_live(site, sha, args.timeout)


def cmd_revert(args):
    site = load_site()
    if site.get("_legacy") is not None:
        print("REVERT REJECTED: repo is in release0 legacy passthrough mode — use git revert manually until release1 lands")
        return 1
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", args.commit or ""):
        print("REVERT REJECTED: commit must be a 7-40 hex SHA (no option injection / symbolic names)")
        return 1
    if not args.yes:
        print("REVERT DRY-RUN: re-run with --yes to execute `git revert <commit>` + build/check + push + live verify")
        return 0
    ctx_errs = verify_repo_context(site)
    if ctx_errs:
        for e in ctx_errs:
            print("REVERT REJECTED:", e)
        return 1
    if git(["status", "--porcelain"]).stdout.strip():
        print("REVERT REJECTED: working tree is not clean (refusing dirty reset or mixed revert)")
        return 1
    git(["fetch", "origin", "main"])
    if git(["rev-parse", "HEAD"]).stdout.strip() != git(["rev-parse", "origin/main"]).stdout.strip():
        print("REVERT REJECTED: local HEAD != origin/main (unpushed local commits or behind/diverged)")
        return 1
    if git(["rev-parse", "--verify", "--quiet", args.commit + "^{commit}"], check=False).returncode != 0:
        print("REVERT REJECTED: commit does not exist in local repository")
        return 1
    if git(["revert", "--no-edit", args.commit], check=False).returncode != 0:
        git(["revert", "--abort"], check=False)
        print("REVERT REJECTED: git revert hit a conflict; ran `git revert --abort`, working tree restored clean")
        return 1
    sha = git(["rev-parse", "HEAD"]).stdout.strip()
    rc = cmd_build()
    if rc == 0:
        rc = cmd_check()
    if rc != 0:
        print(f"REVERT ABORTED BEFORE PUSH: revert commit {sha} fails site gate and was NOT pushed.")
        print(f"Local main now contains unpushed revert commit {sha}; inspect it before further action.")
        return 1
    git(["push", "origin", "main"])
    print(f"[revert] forward-revert pushed as {sha}")
    return wait_for_actions_and_live(site, sha, args.timeout)


def main():
    ap = argparse.ArgumentParser(description="Static site builder, hard gate, and publisher (stdlib only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="Build into memory, pass all gates, atomically update dist/")
    sub.add_parser("check", help="Verify dist/ matches fresh build and passes all gates")
    sp = sub.add_parser("ship", help="Stage explicit paths, commit once, push, wait for green deployment")
    sp.add_argument("paths", nargs="*", help="Explicit repo-relative paths to stage (required)")
    sp.add_argument("--message", default="", help="Commit message")
    sp.add_argument("--yes", action="store_true", help="Execute (otherwise dry-run)")
    sp.add_argument("--timeout", type=int, default=600, help="Max seconds to wait for Actions deploy")
    rv = sub.add_parser("revert", help="Forward git revert of a commit with full gate before push")
    rv.add_argument("commit", help="Commit SHA to revert")
    rv.add_argument("--yes", action="store_true", help="Execute")
    rv.add_argument("--timeout", type=int, default=600)
    vl = sub.add_parser("verify-live", help="Verify public URLs and non-site 404 boundaries")
    vl.add_argument("--commit", default=None)
    vl.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()

    try:
        if args.cmd == "build":
            return cmd_build()
        if args.cmd == "check":
            return cmd_check()
        if args.cmd == "ship":
            if args.yes and not args.message.strip():
                print("SHIP REJECTED: --message is required when executing --yes")
                return 1
            return cmd_ship(args)
        if args.cmd == "revert":
            return cmd_revert(args)
        if args.cmd == "verify-live":
            errs = verify_live_http(load_site(), args.commit or None)
            if errs:
                print("VERIFY-LIVE FAILED:")
                for e in errs:
                    print("  -", e)
                return 1
            print("VERIFY-LIVE PASSED")
            return 0
        return 2
    except GitError as e:
        print("GIT ERROR (aborted safely without force-push):", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
