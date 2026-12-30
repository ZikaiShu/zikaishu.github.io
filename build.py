"""Build the multilingual personal homepage and its article archive."""

import argparse
import calendar
import json
import math
import re
from datetime import date
from email.utils import formatdate
import xml.etree.ElementTree as ET

import markdown
import yaml
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parent
LANGUAGES = {"en": "en", "zh": "zh-CN", "ja": "ja"}
LANGUAGE_LABELS = {"zh": "中文", "en": "EN", "ja": "日本語"}
CATEGORIES = ("education", "daily-life", "society-philosophy", "technology", "others")
GITHUB = "https://github.com/ZikaiShu"


def date_label(value, locale):
    year, month, *day = (int(part) for part in value.split("-"))
    if locale == "en":
        if day:
            return f"{calendar.month_name[month]} {day[0]}, {year}"
        return f"{calendar.month_name[month]} {year}"
    prefix = f"{year}年{month}月"
    return f"{prefix}{day[0]}日" if day else prefix


def date_markup(value, locale):
    return f'<time datetime="{escape(value)}">{escape(date_label(value, locale))}</time>'


def date_range(start, end, locale):
    if locale == "en" and start[:7] == end[:7]:
        month = calendar.month_name[int(start[5:7])]
        first = f'{month} {int(start[8:])}'
        last = f'{int(end[8:])}, {end[:4]}'
        return f'<time datetime="{start}">{first}</time>–<time datetime="{end}">{last}</time>'
    if locale != "en" and start[:7] == end[:7]:
        return f'{date_markup(start, locale)}–<time datetime="{end}">{int(end[8:])}日</time>'
    return f'{date_markup(start, locale)} – {date_markup(end, locale)}'


def meta_parts(work, phrases, pairs):
    return [
        escape(phrases[label].format(value=work[key]))
        for key, label in pairs
        if key in work
    ]


def work_card(work, person, phrases, locale):
    kind = work["type"]
    work_language = work.get("titleLang", "en")
    title = escape(work["title"])
    authors = ", ".join(
        f'<strong>{escape(author)}</strong>' if author == person["name"] else escape(author)
        for author in work["authors"]
    )
    subtitle = ""
    if "translatedTitle" in work:
        subtitle = f'<p class="translation" lang="en">{escape(work["translatedTitle"])}</p>'

    if kind == "patent":
        venue = escape(phrases["patentType"].format(value=work["patentNumber"]))
        details = [escape(work["publicationNumber"]), escape(work["office"])]
        for key, label in (("filingDate", "filed"), ("grantDate", "granted"), ("date", "published")):
            details.append(phrases[label].format(value=date_markup(work[key], locale)))
    else:
        venue = escape(work.get("proceedings", work["venue"]))
        details = meta_parts(
            work, phrases,
            (("volume", "volume"), ("articleNumber", "articleNumber"), ("pages", "pages"),
             ("length", "length"), ("paperNumber", "paperNumber")),
        )
        if "publisher" in work:
            details.insert(0, escape(work["publisher"]))
        if "date" in work:
            details.append(date_markup(work["date"], locale))
        if "presentationDate" in work:
            details.append(phrases["presented"].format(value=date_markup(work["presentationDate"], locale)))
        if "eventStart" in work:
            event = date_range(work["eventStart"], work["eventEnd"], locale)
            details.append(phrases["conferenceDates"].format(value=event) if "date" in work else event)
        if "location" in work:
            details.append(escape(work["location"][locale]))
        if work.get("proceedings"):
            details.insert(0, escape(work["venue"]))

    status = ""
    if kind == "accepted":
        status = f'<p class="status">{escape(phrases["acceptedStatus"])}</p>'
    action = ""
    if "doi" in work:
        doi = escape(work["doi"], quote=True)
        action = f'<a class="reference-link" href="https://doi.org/{doi}" aria-label="DOI {doi}">DOI</a>'
    elif kind == "patent":
        action = f'<a class="reference-link" href="{escape(work["url"], quote=True)}">{escape(phrases["patentRecord"])}</a>'
    title_tag = "h3" if kind == "patent" else "h4"
    return f"""<li class="work" id="{escape(work['id'])}">
  {status}
  <{title_tag} class="work-title" lang="{escape(work_language)}">{title}</{title_tag}>
  {subtitle}
  <p class="authors" lang="en">{authors}</p>
  <p class="venue">{venue}</p>
  <p class="work-details">{' <span class="separator" aria-hidden="true">·</span> '.join(details)}</p>
  {action}
</li>""".replace("\n  \n", "\n")


def work_group(works, kind, person, phrases, locale):
    group_items = "\n".join(
        work_card(work, person, phrases, locale)
        for work in works if work["type"] == kind
    )
    return f"""<div class="work-group" id="{kind}">
  <h3>{escape(phrases[kind])}</h3>
  <ul class="work-list" role="list">{group_items}</ul>
</div>"""


def load_articles():
    articles = {}
    root = ROOT / "src/content/thoughts"
    for path in sorted(root.glob("*/*/*.md")):
        category, slug, locale_file = path.relative_to(root).parts
        locale = Path(locale_file).stem
        if category not in CATEGORIES or locale not in LANGUAGES or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise ValueError(f"Invalid article path: {path}")
        metadata, body = path.read_text(encoding="utf-8").split("\n---\n", 1)
        if not metadata.startswith("---\n"):
            raise ValueError(f"Missing Front Matter: {path}")
        info = yaml.safe_load(metadata[4:])
        for field in ("id", "title", "date", "category", "language", "slug", "summary", "tags", "original"):
            if field not in info:
                raise ValueError(f"{path}: missing {field}")
        if (info["category"], info["slug"], info["language"]) != (category, slug, LANGUAGES[locale]):
            raise ValueError(f"Metadata does not match path: {path}")
        if not isinstance(info["original"], bool) or not isinstance(info["tags"], list):
            raise ValueError(f"Invalid original or tags in {path}")
        info["date"] = date.fromisoformat(str(info["date"])).isoformat()
        group = articles.setdefault(info["id"], {})
        if locale in group or (group and any((item["category"], item["slug"], item["date"]) != (category, slug, info["date"]) for item in group.values())):
            raise ValueError(f"Duplicate or inconsistent article ID: {info['id']}")
        # The file retains its original title. The template provides the visible H1.
        content = body.lstrip("\n")
        first, _, rest = content.partition("\n")
        if first == "# " + info["title"]:
            content = rest.lstrip("\n")
        anchors = iter(range(1, 10000))
        renderer = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "toc"],
            extension_configs={"toc": {"slugify": lambda _title, _sep: f"section-{next(anchors)}", "toc_depth": "2-4"}})
        info["html"] = renderer.convert(content)
        info["toc"] = renderer.toc
        words = len(re.findall(r"\b[\w’-]+\b", content))
        if locale == "en":
            minutes = math.ceil(words / 220)
        else:
            cjk = len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff]", content))
            latin = len(re.findall(r"[A-Za-z0-9]+", content))
            minutes = math.ceil(cjk / 400 + latin / 220)
        info["minutes"] = max(1, minutes)
        group[locale] = info
    used_routes = set()
    for group in articles.values():
        if sum(item["original"] for item in group.values()) != 1:
            raise ValueError("Every article must have one original language")
        route = article_route(group)
        if route in used_routes:
            raise ValueError(f"Duplicate article URL: {route}")
        used_routes.add(route)
    return sorted(articles.values(), key=lambda group: original(group)["date"], reverse=True)


def original(group):
    return next(info for info in group.values() if info["original"])


def original_locale(group):
    return next(locale for locale, info in group.items() if info["original"])


def article_route(group):
    info = original(group)
    return f"thoughts/{info['category']}/{info['slug']}"


def url(locale, route=""):
    return f"/{locale}/" + (route.strip("/") + "/" if route else "")


def link(locale, route, label, css=""):
    extra = f' class="{escape(css)}"' if css else ""
    return f'<a href="{url(locale, route)}"{extra}>{escape(label)}</a>'


def ext_link(href, label, css=""):
    extra = f' class="{escape(css)}"' if css else ""
    return f'<a href="{escape(href, quote=True)}"{extra}>{escape(label)}</a>'


def heading(title, description=""):
    return f'<div class="page-heading"><h1>{escape(title)}</h1>{f"<p>{escape(description)}</p>" if description else ""}</div>'


def page_section(title, content, section_id=""):
    identifier = f' id="{escape(section_id)}"' if section_id else ""
    return f'<section class="page-section"{identifier}><h2>{escape(title)}</h2>{content}</section>'


def paragraph_list(items):
    return "".join(f"<p>{escape(item)}</p>" for item in items)


def item_list(items, css="plain-list"):
    return f'<ul class="{css}" role="list">' + "".join(f"<li>{escape(item)}</li>" for item in items) + "</ul>"


def profiles(data):
    return '<ul class="profile-list" role="list">' + "".join(
        f'<li>{ext_link(profile["url"], profile["name"])}'
        + (f'<small>{escape(profile["detail"])}</small>' if profile.get("detail") else "") + '</li>'
        for profile in data["person"]["profiles"]
    ) + "</ul>"


def identity(data, locale, labels):
    p, q = data["person"], data["locales"][locale]
    native_names = "".join(f'<span lang="{LANGUAGES[key]}">{escape(name)}</span>' for key,name in (("en",p["name"]),("zh",p["nameZh"]),("ja",p["nameJa"])) if key != locale)
    return f"""<div class="identity">
      <h1>{escape(labels["name"])}</h1><p class="native-names">{native_names}</p>
      <p class="position">{escape(q["position"])}</p><p class="affiliation">{escape(q["affiliation"])}</p>
      <p class="identity-detail">{escape(q["degree"])} · {escape(q["location"])}</p>
      <p class="expected">{escape(q["expected"])} · {date_markup(p["expectedCompletion"], locale)}</p>
    </div>"""


def article_card(group, locale, labels):
    actual = group.get(locale)
    info = actual or original(group)
    category = labels["categoryItems"][info["category"]]["title"]
    lang = LANGUAGES[locale] if actual else info["language"]
    flag = labels["unavailable"] if not actual else labels["readingTime"].format(n=info["minutes"])
    return f"""<article class="article-card">
      <p class="card-meta"><span>{escape(category)}</span> · {date_markup(info["date"], locale)} · {escape(flag)}</p>
      <h3 lang="{lang}"><a href="{url(locale, article_route(group))}">{escape(info["title"])}</a></h3>
      <p lang="{lang}">{escape(info["summary"])}</p>
      {link(locale if actual else original_locale(group), article_route(group), labels["read"] if actual else labels["readOriginal"], "text-link")}
    </article>"""


def category_cards(articles, locale, labels):
    cards = []
    for category in CATEGORIES:
        item = labels["categoryItems"][category]
        count = sum(original(group)["category"] == category for group in articles)
        status = labels["articleCount"]["one" if count == 1 else "many"].format(n=count) if count else labels["coming"]
        cards.append(f"""<article class="category-card">
          <h3>{link(locale, f"thoughts/{category}", item["title"])}</h3>
          <p>{escape(item["description"])}</p><span class="card-meta">{escape(status)}</span>
        </article>""")
    return '<div class="card-grid">' + "".join(cards) + "</div>"


def work_updates(data, locale):
    q = data["locales"][locale]
    works = sorted((w for w in data["works"] if w["type"] in ("journal", "conference")),
                   key=lambda w: w["date"], reverse=True)[:3]
    return '<ul class="update-list" role="list">' + "".join(
        f'<li><div class="card-meta">{date_markup(w["date"], locale)} · {escape(q[w["type"]])}</div>'
        f'<a href="{url(locale,"publications")}#{escape(w["id"])}" lang="{escape(w.get("titleLang","en"))}">{escape(w["title"])}</a>'
        f'<p>{escape(w["venue"])}</p></li>' for w in works
    ) + "</ul>"


def research_tracks(locale, labels):
    tracks = (("researchTrack1", "ieee-access-2026"), ("researchTrack2", "tohoku-acoustics-2026"))
    return '<div class="card-grid">' + "".join(
        f'<article class="category-card"><h3>{escape(labels[key]["title"])}</h3><p>{escape(labels[key]["description"])}</p>'
        f'<a class="text-link" href="{url(locale, "publications")}#{anchor}">{escape(labels["viewPapers"])}</a></article>'
        for key, anchor in tracks
    ) + "</div>"


def primary_content(route, data, locale, labels, articles):
    q = data["locales"][locale]
    person = data["person"]
    nav = labels["nav"]
    if not route:
        hero = f'<div class="hero">{identity(data, locale, labels)}<div class="hero-copy"><h2>{escape(q["about"])}</h2>{paragraph_list(q["bio"])}<div class="actions">{link(locale,"about",labels["learnAbout"],"button primary")}{link(locale,"research",labels["exploreResearch"],"button")}</div></div></div>'
        latest = "".join(article_card(group, locale, labels) for group in articles[:3])
        return hero + page_section(q["research"], item_list(q["focus"] + labels["relatedTopics"], "interests"), "research") + f'<div class="split-grid">{page_section(labels["latestResearch"],work_updates(data,locale)+link(locale,"publications",labels["allPublications"],"text-link"),"publications")}{page_section(labels["latestArticles"],latest+link(locale,"thoughts",labels["allThoughts"],"text-link"),"thoughts")}</div>' + page_section(labels["links"], profiles(data), "academic-profiles")
    title = nav[route]
    intro = heading(title, labels["descriptions"][route])
    if route == "about":
        education = []
        if len(data["education"]) != len(q["educationItems"]):
            raise ValueError(f"Incomplete education for {locale}")
        for dates, entry in zip(data["education"], q["educationItems"]):
            end = date_markup(dates["to"], locale) if dates["to"] else escape(q["present"])
            education.append(f'<li><p class="period">{date_markup(dates["from"],locale)} – {end}</p><h3>{escape(entry["institution"])}</h3><p>{escape(entry["degree"])}</p></li>')
        details = f'<ol class="education-list" role="list">{"".join(education)}</ol><p class="program-note">{escape(q["wise"])}</p>'
        extra = ""
        if person.get("showTeaching", True):
            extra += page_section(q["teaching"], item_list(q["teachingItems"]), "teaching")
        if person["cv"]:
            extra += page_section(q["cv"], ext_link(person["cv"], q["cv"]), "cv")
        if person["awards"]:
            extra += page_section(q["awards"], item_list([a[locale] for a in person["awards"]]), "awards")
        return intro + f'<div class="hero compact">{identity(data,locale,labels).replace("<h1>","<h2>").replace("</h1>","</h2>")}<div class="hero-copy">{paragraph_list(q["bio"])}</div></div>' + page_section(q["education"], details, "education") + extra
    if route == "research":
        return intro + page_section(q["research"], item_list(q["focus"], "interests"), "research-interests") + page_section(labels["related"], item_list(labels["relatedTopics"], "interests")) + page_section(labels["researchActivity"], research_tracks(locale, labels)) + page_section(labels["githubProfile"], f'<p>{escape(labels["researchRepoNote"])}</p><div class="actions">{ext_link(GITHUB,labels["githubProfile"],"button")}{link(locale,"projects",nav["projects"],"button")}</div>')
    if route == "publications":
        groups = "".join(work_group(data["works"], key, person, q, locale) for key in ("journal", "conference", "accepted"))
        patents = "".join(work_card(w, person, q, locale) for w in data["works"] if w["type"] == "patent")
        jumps = '<nav class="publication-nav" aria-label="' + escape(q["publications"]) + '">' + "".join(f'<a href="#{key}">{escape(q[key])}</a>' for key in ("journal","conference","accepted","patent")) + "</nav>"
        return intro + f'<p>{escape(labels["publicationIntro"])}</p>{jumps}<section class="page-section" id="publications"><h2>{escape(q["publications"])}</h2>{groups}</section>' + page_section(q["patent"], f'<ul class="work-list patent-list" role="list">{patents}</ul>', "patent")
    if route == "projects":
        repo = "https://github.com/" + data["deployment"]["repository"]
        homepage = f'<article class="category-card"><p class="card-meta">{escape(labels["openSource"])}</p><h3>{escape(labels["projectTitle"])}</h3><p>{escape(labels["projectDescription"])}</p>{ext_link(repo,labels["viewSource"],"text-link")}</article>'
        return intro + page_section(labels["openSource"], homepage) + page_section(labels["researchActivity"], research_tracks(locale, labels)) + f'<p>{escape(labels["researchRepoNote"])}</p>' + ext_link(GITHUB, labels["githubProfile"], "button")
    if route == "thoughts":
        latest = "".join(article_card(group, locale, labels) for group in articles[:6])
        return intro + page_section(labels["categories"], category_cards(articles, locale, labels)) + page_section(labels["latestArticles"], latest or f'<p>{escape(labels["noArticles"])}</p>')
    if route == "contact":
        contact = next(p for p in person["profiles"] if p["name"] == person["contactProfile"])
        copy = f'<p>{escape(q["contactCopy"])}</p>{ext_link(contact["url"],q["contactAction"],"button primary")}'
        if person["publicEmail"]:
            copy += f'<p>{ext_link("mailto:"+person["publicEmail"],person["publicEmail"])}</p>'
        return intro + page_section(nav["contact"],copy) + page_section(q["academicProfiles"],profiles(data), "academic-profiles")
    raise ValueError(route)


def breadcrumbs(locale, labels, components):
    items = [link(locale, "", labels["nav"][""])] + [
        link(locale, route, name) if route is not None else f'<span aria-current="page">{escape(name)}</span>'
        for route, name in components
    ]
    return f'<nav class="breadcrumb" aria-label="{escape(labels["breadcrumb"])}">' + '<span aria-hidden="true">/</span>'.join(items) + "</nav>"


def article_content(group, locale, labels):
    info = group.get(locale)
    source = original(group)
    category = source["category"]
    category_label = labels["categoryItems"][category]["title"]
    crumb = breadcrumbs(locale, labels, [("thoughts",labels["nav"]["thoughts"]),(f"thoughts/{category}",category_label),(None,info["title"] if info else labels["unavailable"])])
    back = link(locale, f"thoughts/{category}", labels["backCategory"].format(category=category_label), "text-link")
    if not info:
        return crumb + heading(labels["unavailable"]) + f'<article class="article-card" lang="{source["language"]}"><h2>{escape(source["title"])}</h2><p>{escape(source["summary"])}</p></article>' + link(original_locale(group), article_route(group), labels["readOriginal"], "button primary") + '<p>'+back+"</p>"
    notice = labels["original"] if info["original"] else labels["translation"]
    if not info["original"]:
        notice = escape(notice) + " · " + link(original_locale(group), article_route(group), labels["readOriginal"])
    else:
        notice = escape(notice)
    tags = "".join(f'<li>{escape(labels["tagItems"].get(tag,tag))}</li>' for tag in info["tags"])
    return f"""{crumb}<article class="essay">
      <header class="article-header"><p class="card-meta">{escape(category_label)} · {date_markup(info["date"],locale)} · {escape(labels["readingTime"].format(n=info["minutes"]))}</p>
      <h1>{escape(info["title"])}</h1><p class="article-summary">{escape(info["summary"])}</p>
      <p class="translation-note">{notice}</p><ul class="interests tags" role="list">{tags}</ul></header>
      <div class="reading-grid"><aside class="article-toc" aria-label="{escape(labels["toc"])}"><h2>{escape(labels["toc"])}</h2>{info["toc"]}</aside>
      <div class="prose">{info["html"]}</div></div>
      <footer class="article-end">{back}</footer>
    </article>"""


def page(data, locale, labels, route, body, title, description, *, available=None, article=None, alias=False, noindex=False):
    base = data["deployment"]["url"].rstrip("/")
    canonical = base + url(locale, route)
    lang = LANGUAGES[locale]
    available = list(LANGUAGES) if available is None else available
    alt = "".join(f'<link rel="alternate" hreflang="{LANGUAGES[l]}" href="{escape(base+url(l,route),quote=True)}">' for l in available)
    default = "en" if "en" in available else available[0]
    alt += f'<link rel="alternate" hreflang="x-default" href="{escape(base+url(default,route),quote=True)}">'
    category = route.split("/")[0]
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{url(locale,key)}"{current if key==category else ""}>{escape(label)}</a>' for key,label in labels["nav"].items())
    langs = "".join(f'<a href="{url(key,route)}" lang="{LANGUAGES[key]}" hreflang="{LANGUAGES[key]}" data-language="{key}"{current if key==locale else ""}>{label}</a>' for key,label in LANGUAGE_LABELS.items())
    meta_title = f"{title} | {labels['name']}" if route else labels["siteName"]
    graph = {"@context":"https://schema.org","@type":"WebPage","name":title,"url":canonical,"inLanguage":lang}
    if article:
        graph = {"@context":"https://schema.org","@type":"BlogPosting","headline":article["title"],"description":article["summary"],"datePublished":article["date"],"inLanguage":lang,"mainEntityOfPage":canonical,"author":{"@type":"Person","name":data["person"]["name"],"url":base+"/"}}
    elif not route:
        graph = {"@context":"https://schema.org","@type":"Person","name":data["person"]["name"],"url":base+"/","alternateName":[data["person"]["nameZh"],data["person"]["nameJa"]],"jobTitle":data["locales"]["en"]["position"],"sameAs":[p["url"] for p in data["person"]["profiles"]],"affiliation":{"@type":"EducationalOrganization","name":data["locales"]["en"]["affiliation"]}}
    jsonld = json.dumps(graph, ensure_ascii=False).replace("<","\\u003c")
    q = data["locales"][locale]
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ""
    work_anchors = " ".join(escape(w["id"],quote=True) for w in data["works"])
    return f"""<!doctype html>
<html lang="{lang}" data-locale="{locale}" data-publication-anchors="{work_anchors}"{" data-root-alias" if alias else ""}>
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{escape(meta_title)}</title><meta name="description" content="{escape(description,quote=True)}">
{robots}
<link rel="canonical" href="{escape(canonical,quote=True)}">{alt}
<link rel="alternate" type="application/rss+xml" title="{escape(labels["rss"])}" href="/{locale}/rss.xml">
<meta property="og:type" content="{'article' if article else 'website'}">
<meta property="og:title" content="{escape(meta_title,quote=True)}"><meta property="og:description" content="{escape(description,quote=True)}"><meta property="og:url" content="{escape(canonical,quote=True)}">
<link rel="stylesheet" href="/assets/site.css"><script src="/assets/site.js"></script>
<script type="application/ld+json">{jsonld}</script>
</head><body><a class="skip-link" href="#main">{escape(q["skip"])}</a>
<header class="masthead"><div class="frame header-grid">
<a class="brand" href="{url(locale)}" lang="en">Zikai Shu</a>
<div class="header-controls"><nav class="language-nav" aria-label="{escape(labels["languageNav"])}">{langs}</nav>
<label class="theme-control"><span class="sr-only">{escape(labels["theme"])}</span><select id="theme" aria-label="{escape(labels["theme"])}"><option value="system">{escape(labels["themeAuto"])}</option><option value="light">{escape(labels["themeLight"])}</option><option value="dark">{escape(labels["themeDark"])}</option></select></label></div>
<nav class="section-nav" aria-label="{escape(labels["navLabel"])}">{nav}<a href="{GITHUB}">GitHub ↗</a></nav>
</div></header>
<main id="main" class="frame content">{body}</main>
<footer class="frame footer"><div><a href="{url(locale)}">{escape(labels["name"])}</a><p>{escape(labels["footer"])} · {escape(q["affiliation"])}</p></div><div class="footer-links">{ext_link(GITHUB,"GitHub")}<a href="/{locale}/rss.xml">{escape(labels["rss"])}</a>{link(locale,"contact",labels["nav"]["contact"])}</div></footer>
</body></html>
"""


def rss(data, locale, labels, articles):
    base = data["deployment"]["url"].rstrip("/")
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    for key,value in (("title",labels["siteName"]+" · "+labels["nav"]["thoughts"]),("link",base+url(locale,"thoughts")),("description",labels["descriptions"]["thoughts"]),("language",LANGUAGES[locale])):
        ET.SubElement(channel,key).text = value
    for group in articles:
        if locale not in group:
            continue
        info = group[locale]
        item = ET.SubElement(channel,"item")
        href = base + url(locale,article_route(group))
        for key,value in (("title",info["title"]),("link",href),("description",info["summary"]),("guid",href),("pubDate",formatdate(date.fromisoformat(info["date"]).toordinal()*86400 - date(1970,1,1).toordinal()*86400, usegmt=True)),("category",labels["categoryItems"][info["category"]]["title"])):
            ET.SubElement(item,key).text = value
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root,encoding="unicode") + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",help="Verify generated files without editing them.")
    args = parser.parse_args()
    data = json.loads((ROOT/"site.json").read_text(encoding="utf-8"))
    articles = load_articles()
    base = data["deployment"]["url"].rstrip("/")
    outputs = {}
    indexed = []
    for locale in LANGUAGES:
        labels = json.loads((ROOT/"src/i18n"/f"{locale}.json").read_text(encoding="utf-8"))
        for route,title in labels["nav"].items():
            body = primary_content(route,data,locale,labels,articles)
            rel = url(locale,route).strip("/")+"/index.html"
            outputs[rel] = page(data,locale,labels,route,body,title,labels["descriptions"][route])
            indexed.append(url(locale,route))
            if locale == "en" and not route:
                outputs["index.html"] = page(data,locale,labels,route,body,title,labels["descriptions"][route],alias=True)
        for category in CATEGORIES:
            route = "thoughts/"+category
            item = labels["categoryItems"][category]
            entries = "".join(article_card(group,locale,labels) for group in articles if original(group)["category"]==category)
            body = breadcrumbs(locale,labels,[("thoughts",labels["nav"]["thoughts"]),(None,item["title"])])+heading(item["title"],item["description"])+(entries or f'<div class="empty"><h2>{escape(labels["coming"])}</h2><p>{escape(labels["noArticles"])}</p></div>')
            outputs[url(locale,route).strip("/")+"/index.html"]=page(data,locale,labels,route,body,item["title"],item["description"])
            indexed.append(url(locale,route))
        for group in articles:
            route = article_route(group)
            info = group.get(locale)
            body = article_content(group,locale,labels)
            outputs[url(locale,route).strip("/")+"/index.html"]=page(data,locale,labels,route,body,info["title"] if info else labels["unavailable"],info["summary"] if info else labels["unavailable"],available=list(group),article=info,noindex=not info)
            if info:
                indexed.append(url(locale,route))
        outputs[f"{locale}/rss.xml"]=rss(data,locale,labels,articles)
    # The originally requested unsuffixed Thoughts paths also point to English equivalents.
    for route in ["thoughts",*("thoughts/"+cat for cat in CATEGORIES),*(article_route(group) for group in articles)]:
        target=url("en",route)
        outputs[route+"/index.html"]=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={target}"><link rel="canonical" href="{base+target}"><title>Zikai Shu</title></head><body><a href="{target}">Continue to the article archive</a></body></html>\n'
    outputs["rss.xml"]=outputs["en/rss.xml"]
    urls="\n".join(f"  <url><loc>{escape(base+path)}</loc></url>" for path in indexed)
    outputs["sitemap.xml"]=f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n'
    outputs["robots.txt"]=f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n"
    outputs[".nojekyll"]=""
    outputs["404.html"]='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found | Zikai Shu</title><link rel="stylesheet" href="/assets/site.css"></head><body><main class="frame content"><h1>Page not found · 页面不存在 · ページが見つかりません</h1><p><a href="/en/">EN</a> · <a href="/zh/">中文</a> · <a href="/ja/">日本語</a></p></main></body></html>'
    docs=ROOT/"docs"
    manifest=docs/".generated.json"
    previous=set(json.loads(manifest.read_text())) if manifest.exists() else set()
    outputs[".generated.json"]=json.dumps(sorted(outputs),ensure_ascii=False,indent=2)+"\n"
    stale=previous-set(outputs)
    for rel,content in outputs.items():
        path=docs/rel
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8")!=content:
                stale.add(rel)
        else:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(content,encoding="utf-8")
    if stale and args.check:
        parser.exit(1,f"Run python3 build.py; missing or stale: {', '.join(sorted(stale))}\n")
    if not args.check:
        for rel in stale:
            path=(docs/rel).resolve()
            if docs.resolve() in path.parents and path.is_file():
                path.unlink()
    print(f"{'Verified' if args.check else 'Rendered'} {len(outputs)} files; {len(indexed)} indexed pages; {len(articles)} article IDs.")


if __name__=="__main__":
    main()
