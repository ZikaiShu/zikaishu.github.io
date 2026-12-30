"""Verify generated HTML links, canonical article equivalents, and RSS/sitemap integrity."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import xml.etree.ElementTree as ET
import json

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
base = json.loads((ROOT / "site.json").read_text())["deployment"]["url"].rstrip("/")
LOCALES = {"en": "en", "zh": "zh-CN", "ja": "ja"}


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links = []
        self.ids = set()
        self.duplicates = []
        self.h1_count = 0
        self.lang = None
        self.canonical = None
        self.alternates = {}
        self.language_paths = {}
        self.feed(text)

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if tag == "html":
            self.lang = attrs.get("lang")
        if tag == "h1":
            self.h1_count += 1
        if "id" in attrs:
            if attrs["id"] in self.ids:
                self.duplicates.append(attrs["id"])
            self.ids.add(attrs["id"])
        if tag in ("a", "link", "script", "img"):
            target = attrs.get("href") or attrs.get("src")
            if target:
                self.links.append(target)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href")
        if tag == "link" and attrs.get("hreflang"):
            self.alternates[attrs["hreflang"]] = attrs.get("href")
        if tag == "a" and attrs.get("data-language"):
            self.language_paths[attrs["data-language"]] = attrs["href"]


def file_for(path):
    target = DOCS / path.lstrip("/")
    return target / "index.html" if path.endswith("/") or target.is_dir() else target


def main():
    parsed = {path: Page(path.read_text(encoding="utf-8")) for path in DOCS.rglob("*.html")}
    errors = []
    for path, page in parsed.items():
        relative = path.relative_to(DOCS)
        errors.extend(f"{relative}: duplicate ID {anchor}" for anchor in page.duplicates)
        if relative.parts[0] in LOCALES:
            locale = relative.parts[0]
            route = "/" + "/".join(relative.parts[:-1]) + "/"
            if page.lang != LOCALES[locale] or page.h1_count != 1 or page.canonical != base + route:
                errors.append(f"{relative}: language, H1, or canonical invalid")
            for other in LOCALES:
                expected = route.replace("/"+locale+"/", "/"+other+"/",1)
                if page.language_paths.get(other) != expected:
                    errors.append(f"{relative}: invalid language switch to {other}")
        for target in page.links:
            parts = urlsplit(target)
            if parts.scheme or parts.netloc:
                if target.startswith(base + "/"):
                    parts = urlsplit(target[len(base):])
                else:
                    continue
            if not parts.path:
                dest = path
            elif parts.path.startswith("/"):
                dest = file_for(unquote(parts.path))
            else:
                errors.append(f"{relative}: unexpected relative path {target}")
                continue
            if not dest.exists():
                errors.append(f"{relative}: missing {target}")
            elif parts.fragment and dest in parsed and unquote(parts.fragment) not in parsed[dest].ids:
                errors.append(f"{relative}: missing anchor {target}")
    sitemap = ET.parse(DOCS / "sitemap.xml")
    indexed = [node.text for node in sitemap.getroot().iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    if len(set(indexed)) != len(indexed):
        errors.append("Duplicate sitemap URLs")
    for address in indexed:
        path = file_for(address[len(base):])
        if path not in parsed or parsed[path].canonical != address:
            errors.append(f"Invalid sitemap URL: {address}")
    for locale in LOCALES:
        feed = ET.parse(DOCS / locale / "rss.xml")
        for item in feed.findall("./channel/item"):
            target = item.findtext("link")
            if not target or target not in indexed:
                errors.append(f"RSS item missing from sitemap: {target}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Checked {len(parsed)} HTML documents, {len(indexed)} indexed URLs, 3 RSS feeds, and all internal links.")


if __name__ == "__main__":
    main()
