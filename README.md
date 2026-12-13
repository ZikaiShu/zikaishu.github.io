# Zikai Shu · Academic Homepage

This project generates three static pages for [ZikaiShu/zikaishu.github.io](https://github.com/ZikaiShu/zikaishu.github.io). English is the default. The Japanese and Simplified Chinese pages include their own URLs, language metadata, and navigation.

## Local preview

```sh
python3 build.py
python3 -m http.server 8765 --bind 127.0.0.1 --directory docs
```

Open [the English homepage](https://zikaishu.github.io/, [the Japanese homepage](https://zikaishu.github.io/ja/), or [the Simplified Chinese homepage](http://zikaishu.github.io/zh/). The generated pages can also be opened directly from the `docs` folder.

## Update the site

- Edit `site.json` to update the profile, education, teaching text, or research interests. Review the relevant strings under `locales.en`, `locales.ja`, and `locales.zh` when changing a position or an affiliation.
- Add each research output once under `works`. Enter the title, authors in publication order, article type, and confirmed date. Use `YYYY-MM` when only the month is known. Record a DOI or page range only when confirmed. Append a new item in the intended display order within its category.
- Keep accepted manuscripts under `accepted` until publication metadata is confirmed. Move the record to the appropriate publication group when it is published.
- The CV, awards, and email fields start empty. Add only approved public content to these fields.
- Run `python3 build.py` and `python3 build.py --check`. Review the generated changes in `docs` before committing. Edit the stylesheet directly at `docs/assets/site.css`.

## Check ORCID updates

```sh
python3 tools/orcid_preview.py
```

This optional command reads public ORCID Works and prints a list of matches and possible additions for review. Compare it with the curated data in `site.json` and make any approved updates there. It writes no files. Page rendering uses the checked-in publication list, so website visitors never depend on the ORCID API.

## GitHub Pages

After the public content is approved, commit the site files to the dedicated repository. In GitHub Pages settings, use **Deploy from a branch** and select **main** and **/docs**. Verify HTTPS enforcement and check the three published addresses before sharing the site.
