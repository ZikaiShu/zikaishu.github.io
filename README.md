# Zikai Shu · Personal Homepage

**Official website:** https://zikaishu.github.io/

- [English](https://zikaishu.github.io/en/)
- [简体中文](https://zikaishu.github.io/zh/)
- [日本語](https://zikaishu.github.io/ja/)
- [GitHub profile](https://github.com/ZikaiShu)

A multilingual static academic homepage, project index, and personal writing archive. The site is built from curated research metadata and Markdown articles using a shared Python generator. GitHub Pages serves the generated `docs/` directory over HTTPS.

## Local preview and build

Use Python 3.9 or newer.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python build.py
python build.py --check
python3 -m http.server 8765 --bind 127.0.0.1 --directory docs
```

Open the local [English homepage](http://127.0.0.1:8765/en/), [Japanese homepage](http://127.0.0.1:8765/ja/), or [Chinese homepage](http://127.0.0.1:8765/zh/). The root chooses a supported browser language or the saved explicit preference, defaulting to English.

## Structure

```text
site.json                     # curated, shared biography and publications
build.py                      # shared layouts, Markdown, RSS, sitemap
requirements.txt
src/
  i18n/                       # English, Chinese, Japanese interface text
  content/thoughts/
    education/
      from-grades-to-life-planning/
        zh.md                 # original Chinese article
        en.md                 # English translation
        ja.md                 # Japanese translation
docs/
  assets/site.css             # shared styles and responsive/dark layout
  assets/site.js              # language preference, theme, legacy links
  en/, zh/, ja/                # generated public pages and localized RSS
  sitemap.xml, robots.txt
tools/orcid_preview.py         # optional read-only ORCID metadata check
tools/check_site.py            # verify generated routes and internal links
```

The five article categories are `education`, `daily-life`, `society-philosophy`, `technology`, and `others`. Empty categories already have pages; their article directories can be created when needed.

## Add a new essay

Create `src/content/thoughts/<category>/<slug>/zh.md` (or use the appropriate original locale). Use the following Front Matter and append the complete Markdown text.

```yaml
---
id: example-article
title: "A confirmed article title"
date: "2026-12-30"
category: education
language: zh-CN
slug: example-article
summary: "A short description of the article."
tags: [education]
original: true
---
```

The ID must be unique across the entire site; language versions share the same ID, category, slug, and date. For each translation, add `en.md` or `ja.md` alongside the original, use its localized title and summary, set `language` to `en` or `ja`, and set `original: false`. A same-language initial H1 matching the front matter title is hidden in the rendered body, leaving the source intact. Missing translations show a localized notice and link to the original. They are excluded from the sitemap and localized RSS feed until published.

Run `python build.py` to regenerate all article pages, categories, Home, Thoughts, RSS feeds, and sitemap automatically. Update translated tag labels in `src/i18n/*.json` as needed.

## Update the academic profile

- Edit `site.json` for curated profile details, education, teaching, and research interests. Review all three locale strings when changing a position or institution.
- Add each research output once under `works`, preserving confirmed title, author order, date, venue, DOI and page information. Use `YYYY-MM` when only the month is known. Keep accepted papers separate until formally published.
- Add only approved public CV, award, or contact information. Keep private materials, research code, credentials, and datasets outside this repository.
- Update `src/i18n/*.json` for localized navigation, project descriptions, and presentation text. No article content is duplicated across templates.

Optional ORCID metadata preview (does not edit files):

```sh
python tools/orcid_preview.py
```

## Verify and deploy

```sh
python build.py
python build.py --check
python tools/check_site.py
git status --short
git add build.py requirements.txt site.json src docs tools/check_site.py README.md .github/workflows/verify.yml .gitignore
git commit -m "Update personal homepage"
git push origin main
```

GitHub Pages can serve the checked-in output from **Deploy from a branch → main → /docs**. For fully automatic source-only updates, select **GitHub Actions** in Settings → Pages. The workflow builds from the latest Markdown and metadata, checks routes, then uploads and deploys `docs/` on pushes to main. Pull requests build and verify without deploying. Retain `docs/.nojekyll`.

The website root and the old `/ja/` and `/zh/` URLs remain accessible. If migrating to another domain, update `deployment.url` in `site.json`, rebuild, and configure the new host's DNS/HTTPS settings.
