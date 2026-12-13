"""Print a read-only ORCID Public API comparison for manual review."""

import json
import sys
import unicodedata
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


DATA = Path(__file__).resolve().parents[1] / "site.json"


def normalized_title(title):
    return " ".join(unicodedata.normalize("NFKC", title).casefold().split())


def normalize_doi(value):
    value = value.strip().casefold()
    for prefix in ("https://doi.org/", "http://dx.doi.org/", "https://dx.doi.org/", "doi:"):
        if value.startswith(prefix):
            return value.removeprefix(prefix).strip()
    return value


def build_report(record, curated):
    by_title = {normalized_title(work["title"]): work["id"] for work in curated}
    by_doi = {normalize_doi(work["doi"]): work["id"] for work in curated if work.get("doi")}
    matched = []
    candidates = []
    seen = set()
    for group in record["group"]:
        for summary in group.get("work-summary", []):
            title = (((summary.get("title") or {}).get("title") or {}).get("value") or "").strip()
            if not title:
                continue
            identifiers = (summary.get("external-ids") or {}).get("external-id", [])
            dois = sorted({
                normalize_doi(item["external-id-value"])
                for item in identifiers
                if item.get("external-id-type", "").casefold() == "doi"
                and item.get("external-id-relationship") in (None, "self")
                and item.get("external-id-value")
            })
            key = (normalized_title(title), tuple(dois))
            if key in seen:
                continue
            seen.add(key)
            local_id = next((by_doi[doi] for doi in dois if doi in by_doi), by_title.get(key[0]))
            work = {"title": title, "type": summary.get("type"), "doi": dois, "putCode": summary.get("put-code")}
            if local_id:
                matched.append({**work, "localId": local_id})
            else:
                candidates.append(work)
    return {"matches": matched, "candidatesForReview": candidates}


def main():
    local = json.loads(DATA.read_text(encoding="utf-8"))
    i_d = local["person"]["orcid"]
    request = Request(f"https://pub.orcid.org/v3.0/{i_d}/works", headers={"Accept": "application/vnd.orcid+json"})
    try:
        with urlopen(request, timeout=15) as response:
            record = json.load(response)
        report = build_report(record, local["works"])
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"ORCID comparison unavailable: {error}. No local files were changed.", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
