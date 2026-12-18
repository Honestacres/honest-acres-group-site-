#!/usr/bin/env python3
"""
Generate the Honest County Report web pages for honestacresgroup.com.

Reads the master reports (DO NOT EDIT the masters) from
  ~/workspace/goals/launch-honest-acres-group/files/honest-county-report-<slug>.md
and produces Astro content-collection files in src/content/county-guides/,
plus web-sized courthouse photos in public/images/county-guides/<slug>/ and
audio in public/audio/<slug>-90-second-rundown.mp3 (only when a rundown file
exists in the goal's audio folder).

Per-master processing (all logged):
  * H1 title line removed (the page template renders the title).
  * "Pilot edition" / "Rollout edition" production-meta lines removed.
  * The "Video Script Notes" section is removed in full — it is internal
    production material (camera directions, internal file references, and the
    planned "James's Take" Shorts notes). No standalone "James's Take" section
    exists in the current masters; it is referenced only inside those notes.
  * In-body courthouse photo embeds are removed — the page template renders
    the courthouse photo at the top of every report with its credit.
  * Backticked local file paths / CREDITS.md references are rewritten to
    point at the on-page "Photo Credits" section (targeted replacements,
    listed below; the script fails loudly if any remain).
  * A "Photo Credits" section is appended, built from each county's
    B-roll CREDITS.md data (transcribed in CREDITS below, verified
    2026-12-17 against the CREDITS.md files).
  * Everything else is carried over verbatim — including the masters'
    flagged-uncertainty language (e.g. Hamilton tax-rate discussion,
    Coleman groundwater sourcing).

Audio wiring: a county page shows "The Honest Chat" player only when its
rundown MP3 exists. To add a county's audio later: drop
<slug>-90-second-rundown.mp3 into the goal audio folder, re-run this script,
rebuild, and push. Comanche's player uses comanche-rundown-james-edit-v2.mp3
(the "Honest Chat" edit) served under the uniform county URL.

Run:  python3 tools/generate-county-guides.py
"""

import re
import shutil
import sys
from pathlib import Path

from PIL import Image

SITE = Path(__file__).resolve().parent.parent
GOAL_FILES = Path.home() / "workspace/goals/launch-honest-acres-group/files"
MASTERS = GOAL_FILES
BROLL = GOAL_FILES / "images" / "b-roll"
AUDIO_SRC = GOAL_FILES / "audio"

CONTENT_OUT = SITE / "src" / "content" / "county-guides"
IMG_OUT = SITE / "public" / "images" / "county-guides"
AUDIO_OUT = SITE / "public" / "audio"

CC = "https://creativecommons.org/licenses"

# slug -> (County name, county seat, region)
COUNTIES = {
    "comanche":   ("Comanche",   "Comanche",      "Cross Timbers"),
    "erath":      ("Erath",      "Stephenville",  "Cross Timbers"),
    "eastland":   ("Eastland",   "Eastland",      "Cross Timbers"),
    "brown":      ("Brown",      "Brownwood",     "Cross Timbers"),
    "hamilton":   ("Hamilton",   "Hamilton",      "Cross Timbers"),
    "mills":      ("Mills",      "Goldthwaite",   "Cross Timbers"),
    "coleman":    ("Coleman",    "Coleman",       "Cross Timbers"),
    "san-saba":   ("San Saba",   "San Saba",      "North Hill Country"),
    "llano":      ("Llano",      "Llano",         "North Hill Country"),
    "mason":      ("Mason",      "Mason",         "North Hill Country"),
    "mcculloch":  ("McCulloch",  "Brady",         "North Hill Country"),
    "burnet":     ("Burnet",     "Burnet",        "North Hill Country"),
    "blanco":     ("Blanco",     "Johnson City",  "North Hill Country"),
    "gillespie":  ("Gillespie",  "Fredericksburg", "North Hill Country"),
    "brazos":     ("Brazos",     "Bryan",         "Brazos"),
    "burleson":   ("Burleson",   "Caldwell",      "Brazos"),
    "grimes":     ("Grimes",     "Anderson",      "Brazos"),
    "leon":       ("Leon",       "Centerville",   "Brazos"),
    "madison":    ("Madison",    "Madisonville",  "Brazos"),
    "robertson":  ("Robertson",  "Franklin",      "Brazos"),
    "washington": ("Washington", "Brenham",       "Brazos"),
}

# slug -> (photographer, license short name, license URL, Wikimedia Commons source page)
# Transcribed from each county's images/b-roll/<slug>/CREDITS.md (verified 2026-12-17).
CREDITS = {
    "blanco":     ("Nicolas Henderson", "CC BY 2.0", f"{CC}/by/2.0",
                   "https://commons.wikimedia.org/wiki/File:Blanco_County_Courthouse,_Johnson_City,_Texas_(8699665467).jpg"),
    "brazos":     ("Larry D. Moore", "CC BY 4.0", f"{CC}/by/4.0",
                   "https://commons.wikimedia.org/wiki/File:Brazos_county_texas_courthouse_2014.jpg"),
    "brown":      ("Renegomezphotography", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:Brown_County_Courthouse_Brownwood.jpg"),
    "burleson":   ("Jim Evans", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:Burleson_County_courthouse.jpg"),
    "burnet":     ("25or6to4", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:Burnet_County_Courthouse_(2018),_Burnet,_TX.jpg"),
    "coleman":    ("25or6to4", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:Coleman_County_Courthouse_(2018),_Coleman,_TX.jpg"),
    "comanche":   ("Larry D. Moore", "CC BY 4.0", f"{CC}/by/4.0",
                   "https://commons.wikimedia.org/wiki/File:Comanche_county_tx_courthouse.jpg"),
    "eastland":   ("Billy Hathorn", "CC BY-SA 3.0", f"{CC}/by-sa/3.0/",
                   "https://commons.wikimedia.org/wiki/File:Eastland_County%2C_TX%2C_Courthouse_Eastland%2C_TX_IMG_6422.JPG"),
    "erath":      ("Renegomezphotography", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:Erath_County_Courthouse_Stephenville_2024.jpg"),
    "gillespie":  ("Travis K. Witt", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:Gillespie_County_Courthouse_Fredericksburg_TX.JPG"),
    "grimes":     ("Patrick Feller", "CC BY 2.0", f"{CC}/by/2.0",
                   "https://commons.wikimedia.org/wiki/File:Grimes_County_Courthouse,_Anderson,_Texas_1803091103_(40753843731).jpg"),
    "hamilton":   ("Larry D. Moore", "CC BY 4.0", f"{CC}/by/4.0",
                   "https://commons.wikimedia.org/wiki/File:Hamilton_county_tx_courthouse_2014.jpg"),
    "leon":       ("Larry D. Moore", "CC BY 4.0", f"{CC}/by/4.0",
                   "https://commons.wikimedia.org/wiki/File:Leon_County_Texas_Courthouse_Southeast_Corner_2019.jpg"),
    "llano":      ("Larry D. Moore", "CC BY 4.0", f"{CC}/by/4.0",
                   "https://commons.wikimedia.org/wiki/File:Llano_courthouse_2010.jpg"),
    "madison":    ("Larry D. Moore", "CC BY 4.0", f"{CC}/by/4.0",
                   "https://commons.wikimedia.org/wiki/File:Madison_County_Texas_Courthouse_2019.jpg"),
    "mason":      ("Aualliso", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:Mason_County_Courthouse_August_2020.jpg"),
    "mcculloch":  ("Renegomezphotography", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:McCulloch_County_Courthouse_Brady.jpg"),
    "mills":      ("Billy Hathorn", "CC BY-SA 3.0", f"{CC}/by-sa/3.0/",
                   "https://commons.wikimedia.org/wiki/File:Mills_County,_TX,_courthouse_IMG_0779.JPG"),
    "robertson":  ("CenTexSkyPix", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:Post2-3.jpg"),
    "san-saba":   ("Aualliso", "CC BY-SA 4.0", f"{CC}/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:San_Saba_County_Courthouse_September_2020.jpg"),
    "washington": ("Patrick Feller", "CC BY 2.0", f"{CC}/by/2.0",
                   "https://commons.wikimedia.org/wiki/File:Washington_County_Courthouse,_Brenham,_Texas_1711051205_(38449714846).jpg"),
}

# Extra honest-caption notes that must travel with a photo (from CREDITS.md).
PHOTO_NOTES = {
    "mason": (
        "This photograph, taken in August 2020, shows the historic 1910 courthouse "
        "before the February 2021 arson fire that gutted it. The courthouse was "
        "rebuilt behind its surviving sandstone walls to its 1910 appearance and "
        "rededicated on July 13, 2024; no photograph of the rebuilt building was "
        "available from an approved source when this report was prepared, so the "
        "pre-fire photo is used and labeled for what it is."
    ),
}

CREDITS_REF = "the photo credits at the end of this page"

# Targeted rewrites of local-file references in master prose -> on-page credits.
REPLACEMENTS = [
    ("(full credit in the county photo library, CREDITS.md)",
     f"(full credit in {CREDITS_REF})"),
    ("(see `images/b-roll/brazos/CREDITS.md`)",
     f"(see {CREDITS_REF})"),
    ("Full credit is recorded in `files/images/b-roll/brown/CREDITS.md`.",
     f"Full credit is recorded in {CREDITS_REF}."),
    ("full credit record in `files/images/b-roll/burleson/CREDITS.md`.",
     f"full credit record in {CREDITS_REF}."),
    ("full record in `files/images/b-roll/burleson/CREDITS.md`.",
     f"full record in {CREDITS_REF}."),
    ("(photo file: `images/b-roll/burnet/burnet-county-courthouse.jpg`) ",
     ""),
    ("(see the CREDITS.md file with the photo)",
     f"(full credit in {CREDITS_REF})"),
    ("full credit in `images/b-roll/coleman/CREDITS.md`)",
     f"full credit in {CREDITS_REF})"),
    ("(photo license and credit in `images/b-roll/coleman/CREDITS.md`)",
     f"(photo license and credit in {CREDITS_REF})"),
    ("(full credit in the Erath B-roll library, `files/images/b-roll/erath/CREDITS.md`)",
     f"(full credit in {CREDITS_REF})"),
    ("Full credit record: `files/images/b-roll/erath/CREDITS.md`.",
     f"Full credit record in {CREDITS_REF}."),
    ("— see `images/b-roll/gillespie/gillespie-county-courthouse.jpg`.",
     "— pictured at the top of this page."),
    ("(full credit in that folder's CREDITS.md)",
     f"(full credit in {CREDITS_REF})"),
    ("(see the Hamilton B-roll library CREDITS.md)",
     f"(see {CREDITS_REF})"),
    ("full credit in the county B-roll library (CREDITS.md)",
     f"full credit in {CREDITS_REF}"),
    (": `files/images/b-roll/llano/llano-county-courthouse.jpg` — ",
     " — "),
    ("See that folder's CREDITS.md for the full license record.",
     f"See {CREDITS_REF} for the full license record."),
    ("(full credit in the Madison B-roll library, `files/images/b-roll/madison/CREDITS.md`)",
     f"(full credit in {CREDITS_REF})"),
    ("Full credit record: `files/images/b-roll/madison/CREDITS.md`.",
     f"Full credit record in {CREDITS_REF}."),
    ("(`files/images/b-roll/mason/mason-county-courthouse.jpg`)",
     "(pictured at the top of this page)"),
    ("full credit in the county B-roll library's CREDITS.md.",
     f"full credit in {CREDITS_REF}."),
    ("(full credit and license record in the county B-roll library's CREDITS.md)",
     f"(full credit in {CREDITS_REF})"),
    ("recorded in CREDITS.md is corroborated",
     "recorded in this page's photo credits is corroborated"),
    ("filed in the Mills County B-roll library (`images/b-roll/mills/mills-county-courthouse.jpg`; full credit in that folder's CREDITS.md)",
     f"full credit in {CREDITS_REF}"),
    ("credit recorded in the county B-roll CREDITS.md.",
     f"credit recorded in {CREDITS_REF}."),
    ("recorded in `images/b-roll/robertson/CREDITS.md` and in the Section 1 caption",
     f"recorded in {CREDITS_REF} and in the Section 1 caption"),
    ("Full credit in the county B-roll library's CREDITS.md.",
     f"Full credit in {CREDITS_REF}."),
    ("(full credit in the Washington B-roll library, `files/images/b-roll/washington/CREDITS.md`)",
     f"(full credit in {CREDITS_REF})"),
    ("Full credit record: `files/images/b-roll/washington/CREDITS.md`.",
     f"Full credit record in {CREDITS_REF}."),
    ("filed in this report's B-roll library, `images/b-roll/eastland/`.",
     f"full credit in {CREDITS_REF}."),
]


def words(text):
    return len(text.split())


def process_master(slug):
    name, seat, region = COUNTIES[slug]
    author, license_name, license_url, source_url = CREDITS[slug]
    src = MASTERS / f"honest-county-report-{slug}.md"
    raw = src.read_text(encoding="utf-8")
    lines = raw.split("\n")
    log = []

    # 1. Drop the H1 line.
    assert lines[0].startswith("# Honest County Report"), f"{slug}: unexpected H1: {lines[0]!r}"
    lines = lines[1:]
    log.append("H1 removed (template renders title)")

    # 2. Drop Pilot/Rollout edition meta lines.
    kept = []
    for ln in lines:
        if re.match(r"^\*\*(Pilot|Rollout) edition\*\*", ln):
            log.append(f"edition meta line removed: {ln[:60]}...")
            continue
        kept.append(ln)
    lines = kept

    # 3. Remove the Video Script Notes section (up to the next H2).
    out, i, removed_words = [], 0, 0
    while i < len(lines):
        if lines[i].startswith("## Video Script Notes"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("## "):
                j += 1
            removed_words = words("\n".join(lines[i:j]))
            log.append(f"Video Script Notes section removed ({removed_words} words, internal production material)")
            i = j
            continue
        out.append(lines[i])
        i += 1
    lines = out

    # 4. Remove in-body image embeds (template renders the courthouse photo).
    kept = []
    for ln in lines:
        if re.match(r"^!\[.*\]\(images/b-roll/[^)]+\)\s*$", ln):
            log.append("in-body courthouse embed removed (template figure replaces it)")
            continue
        kept.append(ln)
    lines = kept
    body = "\n".join(lines)

    # 5. Targeted prose rewrites for local file references.
    for old, new in REPLACEMENTS:
        if old in body:
            body = body.replace(old, new)
            log.append(f"prose rewrite: {old[:50]}...")

    # 6. Hard checks: nothing internal may survive.
    problems = []
    for pat, label in [
        (r"CREDITS\.md", "CREDITS.md reference"),
        (r"`[^`]*images/b-roll[^`]*`", "backticked b-roll path"),
        (r"`[^`]*files/images[^`]*`", "backticked files/images path"),
        (r"images/b-roll/", "raw b-roll path"),
        (r"Video Script Notes", "Video Script Notes"),
        (r"james-take", "james-take reference"),
        (r"James's Take|James’s Take", "James's Take reference"),
        (r"\*\*(Pilot|Rollout) edition\*\*", "edition meta line"),
    ]:
        if re.search(pat, body):
            problems.append(label)
    if problems:
        raise SystemExit(f"{slug}: FAILED checks: {problems}")

    # 7. Append the Photo Credits section.
    note = PHOTO_NOTES.get(slug)
    credits_section = (
        "\n\n## Photo Credits\n\n"
        f"- **The {name} County Courthouse, {seat}, Texas** — Photo: "
        f"[{author}]({source_url}), [{license_name}]({license_url}), via Wikimedia Commons. "
        "The web image is a resized copy of the original; the license terms above apply to it."
    )
    if note:
        credits_section += f"\n\n{note}"
    body = body.rstrip() + credits_section + "\n"

    # 8. Audio wiring.
    if slug == "comanche":
        audio_file = AUDIO_SRC / "comanche-rundown-james-edit-v2.mp3"
    else:
        audio_file = AUDIO_SRC / f"{slug}-90-second-rundown.mp3"
    has_audio = audio_file.exists()
    if has_audio:
        AUDIO_OUT.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(audio_file, AUDIO_OUT / f"{slug}-90-second-rundown.mp3")
        log.append(f"audio wired: {audio_file.name} -> /audio/{slug}-90-second-rundown.mp3")
    else:
        log.append("audio: no rundown file yet — player slot stays hidden until the file lands")

    # 9. Photo: copy + web-size the courthouse photo.
    photo_matches = sorted((BROLL / slug).glob("*courthouse*.jpg"))
    assert len(photo_matches) == 1, f"{slug}: expected 1 courthouse photo, found {photo_matches}"
    photo_src = photo_matches[0]
    photo_dir = IMG_OUT / slug
    photo_dir.mkdir(parents=True, exist_ok=True)
    photo_dest = photo_dir / f"{slug}-county-courthouse.jpg"
    with Image.open(photo_src) as im:
        orig_size = photo_src.stat().st_size
        im = im.convert("RGB")
        im.thumbnail((1600, 1600))
        im.save(photo_dest, "JPEG", quality=85)
    log.append(f"photo: {orig_size//1024} KB original -> {photo_dest.stat().st_size//1024} KB web copy")

    # 10. Frontmatter + write the collection file.
    photo_alt = f"The {name} County Courthouse in {seat}, Texas"
    if slug == "mason":
        photo_alt = ("The Mason County Courthouse in Mason, Texas — the historic 1910 "
                     "courthouse, photographed in August 2020 before the 2021 fire")
    description = (
        f"The Honest County Report for {name} County, Texas — the land, water, "
        "agriculture, wildlife, market snapshot, taxes, and minerals, from "
        "Honest Acres Group, brokered by Access Realty LLC."
    )
    fm = (
        "---\n"
        f'title: "Honest County Report — {name} County, Texas"\n'
        f'description: "{description}"\n'
        f'county: "{name}"\n'
        f'seat: "{seat}"\n'
        f'region: "{region}"\n'
        f'photo: "/images/county-guides/{slug}/{slug}-county-courthouse.jpg"\n'
        f'photoAlt: "{photo_alt}"\n'
        f'photoCredit: "{author}, {license_name}, via Wikimedia Commons"\n'
        f'photoSource: "{source_url}"\n'
        f'licenseUrl: "{license_url}"\n'
        f'license: "{license_name}"\n'
        f"audio: {str(has_audio).lower()}\n"
        "---\n\n"
    )
    CONTENT_OUT.mkdir(parents=True, exist_ok=True)
    (CONTENT_OUT / f"{slug}.md").write_text(fm + body.lstrip("\n"), encoding="utf-8")
    return {
        "slug": slug, "name": name, "region": region,
        "master_words": words(raw), "page_words": words(body),
        "sections": len(re.findall(r"^## ", body, flags=re.M)),
        "audio": has_audio, "log": log,
    }


def main():
    results = []
    for slug in COUNTIES:
        results.append(process_master(slug))
    print(f"{'county':12} {'region':18} {'master':>7} {'page':>7} {'sects':>5}  audio")
    for r in results:
        print(f"{r['slug']:12} {r['region']:18} {r['master_words']:>7} {r['page_words']:>7} "
              f"{r['sections']:>5}  {'YES' if r['audio'] else 'no'}")
        for entry in r["log"]:
            print(f"             - {entry}")
    print(f"\nTotal: {len(results)} counties processed.")


if __name__ == "__main__":
    main()
