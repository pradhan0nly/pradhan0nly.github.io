"""Add new Google Scholar publications to _bibliography/papers.bib.

This script only ever APPENDS. Entries already in papers.bib are left exactly as
they are (hand-edited fields such as `preview`, `note`, corrected venues, and
entries Scholar does not list yet are preserved). A Scholar publication is
considered "already present" when its normalised title matches an existing entry.

New entries are appended without a `preview` image; add one by hand afterwards.
"""
import os
import re
import sys

import yaml

BIB_PATH = "_bibliography/papers.bib"
CONFIG_PATH = "_config.yml"


def _field(entry: str, name: str) -> str:
    """Return the value of a bibtex field, handling nested braces."""
    m = re.search(r"\b" + name + r"\s*=\s*", entry, re.IGNORECASE)
    if not m:
        return ""
    i = m.end()
    if i >= len(entry):
        return ""
    if entry[i] == '"':
        j = entry.find('"', i + 1)
        return entry[i + 1 : j if j != -1 else len(entry)]
    if entry[i] != "{":
        j = re.search(r"[,\n}]", entry[i:])
        return entry[i : i + j.start()] if j else entry[i:]
    depth = 0
    for j in range(i, len(entry)):
        if entry[j] == "{":
            depth += 1
        elif entry[j] == "}":
            depth -= 1
            if depth == 0:
                return entry[i + 1 : j]
    return entry[i + 1 :]


def _key(entry: str) -> str:
    m = re.match(r"\s*@\w+\s*\{\s*([^,\s]+)", entry)
    return m.group(1) if m else ""


def norm_title(title: str) -> str:
    title = re.sub(r"\\[a-zA-Z]+", " ", title)  # drop latex commands
    return re.sub(r"[^a-z0-9]", "", title.lower())


def split_entries(text: str) -> list:
    """Split bibtex text into entry strings (each starting with '@')."""
    parts = re.split(r"(?m)^(?=@)", text)
    return [p.strip() for p in parts if p.strip().startswith("@")]


def merge(existing_text: str, scholar_entries: list):
    """Return (new_text, added_entries). Existing text is kept verbatim."""
    existing = split_entries(existing_text)
    titles = {norm_title(_field(e, "title")) for e in existing}
    keys = {_key(e) for e in existing}

    added = []
    for entry in scholar_entries:
        t = norm_title(_field(entry, "title"))
        if not t or t in titles:
            continue
        key = _key(entry)
        if key in keys:  # same key, different paper: make the key unique
            n = 2
            while f"{key}_{n}" in keys:
                n += 1
            entry = entry.replace(key, f"{key}_{n}", 1)
            key = f"{key}_{n}"
        titles.add(t)
        keys.add(key)
        added.append(entry.strip())

    if not added:
        return existing_text, []
    new_text = existing_text.rstrip() + "\n\n" + "\n\n".join(added) + "\n"
    return new_text, added


def fetch_scholar_bibtex(scholar_id: str) -> list:
    from scholarly import scholarly

    author = scholarly.search_author_id(scholar_id)
    scholarly.fill(author, sections=["publications"])
    entries = []
    for pub in author.get("publications", []):
        try:
            scholarly.fill(pub)
            bib = pub.get("bibtex", "")
            if bib.strip():
                entries.append(bib)
                print(f"Fetched: {pub.get('bib', {}).get('title', 'Unknown')}")
        except Exception as e:
            print(f"Could not fetch full details for a publication: {e}")
    return entries


def main() -> int:
    if not os.path.exists(CONFIG_PATH):
        print("Config file not found.")
        return 1
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        scholar_id = (yaml.safe_load(f) or {}).get("scholar_userid")
    if not scholar_id:
        print("No scholar_userid found in _config.yml")
        return 1

    print(f"Fetching publications for Scholar ID: {scholar_id}")
    try:
        scholar_entries = fetch_scholar_bibtex(scholar_id)
    except Exception as e:
        print(f"Failed to fetch data from Scholar: {e}")
        return 0  # leave papers.bib untouched
    if not scholar_entries:
        print("No bibtex content found; papers.bib left unchanged.")
        return 0

    existing_text = ""
    if os.path.exists(BIB_PATH):
        with open(BIB_PATH, "r", encoding="utf-8") as f:
            existing_text = f.read()

    new_text, added = merge(existing_text, scholar_entries)
    if not added:
        print("No new publications; papers.bib left unchanged.")
        return 0

    os.makedirs(os.path.dirname(BIB_PATH), exist_ok=True)
    with open(BIB_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_text)
    print(f"Added {len(added)} new publication(s) to {BIB_PATH}:")
    for e in added:
        print(f"  - {_field(e, 'title')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
