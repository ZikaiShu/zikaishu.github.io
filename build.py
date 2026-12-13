"""Render the public GitHub Pages files from site.json. Standard library only."""

import argparse
import calendar
import json
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parent
LANGUAGES = {"en": "", "ja": "ja/", "zh": "zh/"}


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
</li>"""


def work_group(works, kind, person, phrases, locale):
    group_items = "\n".join(
        work_card(work, person, phrases, locale)
        for work in works if work["type"] == kind
    )
    return f"""<div class="work-group" id="{kind}">
  <h3>{escape(phrases[kind])}</h3>
  <ul class="work-list" role="list">{group_items}</ul>
</div>"""


def render(data, locale):
    phrases = data["locales"][locale]
    person = data["person"]
    text = {key: escape(value) for key, value in phrases.items() if isinstance(value, str)}
    relative = "../" if LANGUAGES[locale] else "./"
    site = data["deployment"]["url"]
    canonical = site + LANGUAGES[locale]
    name = escape(person["name"])
    native_names = f'<span lang="zh-Hans">{escape(person["nameZh"])}</span><span lang="ja">{escape(person["nameJa"])}</span>'
    alternates = "\n  ".join(
        f'<link rel="alternate" hreflang="{data["locales"][key]["lang"]}" href="{escape(site + path, quote=True)}">'
        for key, path in LANGUAGES.items()
    )
    language_links = "".join(
        f'<a href="{relative}{path}index.html" lang="{data["locales"][key]["lang"]}" '
        f'hreflang="{data["locales"][key]["lang"]}"'
        f'{" aria-current=" + chr(34) + "page" + chr(34) if key == locale else ""}>'
        f'{escape(data["locales"][key]["language"])}</a>'
        for key, path in LANGUAGES.items()
    )
    nav = "".join(
        f'<a href="#{target}">{text[label]}</a>'
        for target, label in (("about", "about"), ("research", "researchNav"),
                              ("publications", "publications"), ("teaching", "teachingNav"),
                              ("contact", "contact"))
    )
    interests = "".join(f'<li>{escape(topic)}</li>' for topic in phrases["focus"])
    bio = "".join(f'<p>{escape(paragraph)}</p>' for paragraph in phrases["bio"])
    graduation = date_markup(person["expectedCompletion"], locale)
    education = []
    if len(data["education"]) != len(phrases["educationItems"]):
        raise ValueError(f"Incomplete education text for {locale}")
    for index, (dates, entry) in enumerate(zip(data["education"], phrases["educationItems"])):
        start = date_markup(dates["from"], locale)
        end = date_markup(dates["to"], locale) if dates["to"] else text["present"]
        expected = f'<p class="muted">{text["expected"]} · {graduation}</p>' if index == 0 else ""
        education.append(f"""<li>
  <p class="period">{start} – {end}</p>
  <h3>{escape(entry['institution'])}</h3>
  <p>{escape(entry['degree'])}</p>{expected}
</li>""")
    teaching = "".join(f'<li>{escape(item)}</li>' for item in phrases["teachingItems"])
    profiles = "".join(
        f'<li><a href="{escape(profile["url"], quote=True)}"><span>{escape(profile["name"])}</span>'
        + (f'<span class="profile-detail">{escape(profile["detail"])}</span>' if profile.get("detail") else "")
        + '</a></li>'
        for profile in person["profiles"]
    )
    contact_profile = next(profile for profile in person["profiles"] if profile["name"] == person["contactProfile"])
    contact_link = f'<a class="contact-link" href="{escape(contact_profile["url"], quote=True)}">{text["contactAction"]}</a>'
    if person["publicEmail"]:
        email = escape(person["publicEmail"], quote=True)
        contact_link += f' <a class="contact-link" href="mailto:{email}">{email}</a>'
    extras = ""
    if person["cv"]:
        extras += f'<section id="cv"><h2>{text["cv"]}</h2><a href="{escape(person["cv"], quote=True)}">{text["cv"]}</a></section>'
    if person["awards"]:
        awards = "".join(f'<li>{escape(award[locale])}</li>' for award in person["awards"])
        extras += f'<section id="awards"><h2>{text["awards"]}</h2><ul>{awards}</ul></section>'
    groups = "\n".join(work_group(data["works"], key, person, phrases, locale) for key in ("journal", "conference", "accepted"))
    patent_items = "\n".join(
        work_card(work, person, phrases, locale) for work in data["works"] if work["type"] == "patent"
    )
    structured = {
        "@context": "https://schema.org", "@type": "Person", "name": person["name"],
        "alternateName": [person["nameZh"], person["nameJa"]],
        "url": site, "jobTitle": data["locales"]["en"]["position"], "sameAs": [p["url"] for p in person["profiles"]],
        "affiliation": {"@type": "EducationalOrganization", "name": data["locales"]["en"]["affiliation"]},
    }
    json_ld = json.dumps(structured, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="{text['lang']}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#102b4d">
  <title>{text['siteTitle']}</title>
  <meta name="description" content="{text['description']}">
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  {alternates}
  <link rel="alternate" hreflang="x-default" href="{escape(site, quote=True)}">
  <meta property="og:type" content="profile">
  <meta property="og:title" content="{text['siteTitle']}">
  <meta property="og:description" content="{text['description']}">
  <meta property="og:url" content="{escape(canonical, quote=True)}">
  <link rel="stylesheet" href="{relative}assets/site.css">
  <script type="application/ld+json">{json_ld}</script>
</head>
<body>
  <a class="skip-link" href="#main">{text['skip']}</a>
  <header class="masthead">
    <div class="frame masthead-inner">
      <a class="brand" href="{relative}index.html" lang="en">{name}</a>
      <nav class="section-nav" aria-label="{text['sectionNav']}">{nav}</nav>
      <nav class="language-nav" aria-label="{text['languageNav']}">{language_links}</nav>
    </div>
  </header>
  <main id="main">
    <div class="intro-band">
      <div class="frame intro-grid">
        <div class="identity">
          <h1 lang="en">{name}</h1>
          <p class="native-names">{native_names}</p>
          <p class="position">{text['position']}</p>
          <p class="affiliation">{text['affiliation']}</p>
          <p class="identity-detail">{text['degree']} <span aria-hidden="true">·</span> {text['location']}</p>
          <p class="expected">{text['expected']} <span aria-hidden="true">·</span> {graduation}</p>
        </div>
        <section class="about" aria-labelledby="about" id="about-section">
          <h2 id="about">{text['about']}</h2>
          {bio}
        </section>
      </div>
    </div>
    <div class="frame content">
      <div class="background-grid">
        <section id="research" aria-labelledby="research-heading">
          <h2 id="research-heading">{text['research']}</h2>
          <ul class="interests" role="list">{interests}</ul>
        </section>
        <section id="education" aria-labelledby="education-heading">
          <h2 id="education-heading">{text['education']}</h2>
          <ol class="education-list" role="list">{''.join(education)}</ol>
          <p class="program-note">{text['wise']}</p>
        </section>
      </div>
      <section class="wide-section" id="publications" aria-labelledby="publications-heading">
        <div class="publication-heading">
          <h2 id="publications-heading">{text['publications']}</h2>
          <nav class="publication-nav" aria-label="{text['publications']}">
            <a href="#journal">{text['journal']}</a>
            <a href="#conference">{text['conference']}</a>
            <a href="#accepted">{text['accepted']}</a>
          </nav>
        </div>
        {groups}
      </section>
      <section class="wide-section" id="patents" aria-labelledby="patents-heading">
        <h2 id="patents-heading">{text['patent']}</h2>
        <ul class="work-list patent-list" role="list">{patent_items}</ul>
      </section>
      <div class="background-grid bottom-grid">
        <section id="teaching" aria-labelledby="teaching-heading">
          <h2 id="teaching-heading">{text['teaching']}</h2>
          <ul class="teaching-list">{teaching}</ul>
        </section>
        <section id="academic-profiles" aria-labelledby="profiles-heading">
          <h2 id="profiles-heading">{text['academicProfiles']}</h2>
          <ul class="profile-list" role="list">{profiles}</ul>
        </section>
      </div>
      {extras}
      <section class="contact" id="contact" aria-labelledby="contact-heading">
        <div><h2 id="contact-heading">{text['contact']}</h2><p>{text['contactCopy']}</p></div>
        {contact_link}
      </section>
    </div>
  </main>
  <footer class="frame footer">
    <span lang="en">{name}</span><span>{text['affiliation']}</span>
  </footer>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify generated files without editing them.")
    args = parser.parse_args()
    data = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    site = data["deployment"]["url"]
    outputs = {f"{path}index.html": render(data, key) for key, path in LANGUAGES.items()}
    urls = "\n".join(f"  <url><loc>{escape(site + path)}</loc></url>" for path in LANGUAGES.values())
    outputs["sitemap.xml"] = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n'
    outputs["robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {site}sitemap.xml\n"
    outputs[".nojekyll"] = ""

    stale = []
    for relative, content in outputs.items():
        path = ROOT / "docs" / relative
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(relative)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if stale:
        parser.exit(1, f"Run python3 build.py; missing or stale: {', '.join(stale)}\n")
    print(f"{'Verified' if args.check else 'Rendered'} {len(outputs)} files for {site}")


if __name__ == "__main__":
    main()
