#!/usr/bin/env python3
"""
Download the California Rules of Court and rebuild the plain-text copies.

Source: https://courts.ca.gov/forms-rules/rules-court
Usage:  python3 update_crc.py

The Judicial Council publishes each title as a PDF. The URLs carry a version
suffix that changes whenever a title is reposted (roc-title-3_3.pdf became
roc-title-3_3 after an earlier roc-title-3_2), so the download URLs are
discovered from the index page rather than hardcoded. Only the slug stem is
matched, which keeps output filenames stable across reposts.

Nothing run-dependent is written into the output files -- no retrieval
timestamp, no run number. If the Judicial Council has not changed a title, the
rebuilt file is byte-identical and produces no diff. That is what makes the
commit history a usable record of when each rule actually changed.
"""

import os
import re
import subprocess
import sys
import tempfile
from html import unescape
from urllib.parse import urljoin

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RULES_DIR = os.path.join(SCRIPT_DIR, "rules")
PDF_DIR = os.path.join(SCRIPT_DIR, "pdf")

INDEX_URL = "https://courts.ca.gov/forms-rules/rules-court"

# Slug stem -> output name. The Judicial Council's slugs are stable even though
# the version suffixes are not. A slug listed here but missing from the index
# page is treated as an error, so a site redesign fails loudly instead of
# silently shrinking the corpus.
DOCUMENTS = {
    "roc-title-1": "Title 01 - Rules Applicable to All Courts",
    "roc-title-2": "Title 02 - Trial Court Rules",
    "roc-title-3": "Title 03 - Civil Rules",
    "roc-title-4": "Title 04 - Criminal Rules",
    "roc-title-5": "Title 05 - Family and Juvenile Rules",
    "roc-title-6": "Title 06 - Reserved",
    "roc-title-7": "Title 07 - Probate and Mental Health Rules",
    "roc-title-8": "Title 08 - Appellate Rules",
    "roc-title-9": "Title 09 - Law Practice, Attorneys, and Judges",
    "roc-title-10": "Title 10 - Judicial Administration Rules",
    "roc-standards-judicial-administration": "Standards of Judicial Administration",
    "roc-ethics-standards-neutral-arbitrators": "Ethics Standards for Neutral Arbitrators",
    "appendix": "Appendix A - Judicial Council Legal Forms List",
    "appendix_b": "Appendix B - Liability Limits of a Parent or Guardian",
    "roc-appendix-c": "Appendix C - Family Law Information Centers",
    "roc-appendix-d": "Appendix D - Judicial Council Governance Policies",
    "roc-appendix-e": "Appendix E - Financial Eligibility for Appointed Counsel",
    "roc-appendix-f": "Appendix F - Juvenile Dependency Counsel Collections",
    "roc-appendix-g": "Appendix G - Parliamentary Procedures",
    "roc-appendix-h": "Appendix H - Civil Penalty to Cure Proposition 65 Violation",
    "roc-appendix-i": "Appendix I - Emergency Rules Related to COVID-19",
}

# Titles whose absence should abort the run. The appendices come and go; the
# numbered titles do not. Title 6 has been reserved since the 2007
# reorganization and the Council delisted its PDF from the index in August
# 2026 — treat it as optional so the reserved stub's absence does not abort
# the other twenty documents. It stays in DOCUMENTS so a relisted PDF is
# picked up automatically.
REQUIRED = {
    k for k in DOCUMENTS
    if k.startswith("roc-title-") and k != "roc-title-6"
}


def slug_stem(href):
    """Reduce a PDF href to its version-independent slug.

    '/system/files?file=file/roc-title-3_3.pdf' -> 'roc-title-3'
    """
    basename = href.rsplit("/", 1)[-1]
    basename = basename.split("?")[0]
    if not basename.endswith(".pdf"):
        return None
    stem = basename[: -len(".pdf")]
    # Strip a trailing repost counter, but keep 'appendix_b' intact.
    stem = re.sub(r"_\d+$", "", stem)
    return stem


def fetch_index():
    result = subprocess.run(
        ["curl", "-sL", "--fail", "--max-time", "120", INDEX_URL],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise SystemExit(f"Could not fetch the rules index page: {result.stderr.strip()}")
    return result.stdout


def discover_urls(html_text):
    """Map slug stem -> absolute PDF URL, for every document we care about."""
    found = {}
    for match in re.finditer(r'href="([^"]*\.pdf[^"]*)"', html_text):
        href = unescape(match.group(1))
        stem = slug_stem(href)
        if stem in DOCUMENTS and stem not in found:
            found[stem] = urljoin(INDEX_URL, href)
    return found


def extract_text(pdf_path):
    """Run pdftotext in layout mode and normalize trailing whitespace."""
    result = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", pdf_path, "-"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"pdftotext failed: {result.stderr.strip()}")
    text = result.stdout.replace("\r\n", "\n").replace("\f", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip() + "\n"


def main():
    os.makedirs(RULES_DIR, exist_ok=True)
    os.makedirs(PDF_DIR, exist_ok=True)

    print(f"Fetching {INDEX_URL} ...")
    urls = discover_urls(fetch_index())
    print(f"  Found {len(urls)} of {len(DOCUMENTS)} known documents")

    missing_required = REQUIRED - set(urls)
    if missing_required:
        raise SystemExit(
            "Aborting: the index page no longer lists these required titles, "
            "which usually means the site was restructured -- "
            f"{', '.join(sorted(missing_required))}"
        )

    for stem in sorted(DOCUMENTS):
        if stem not in urls:
            print(f"  Skipping {stem} - not listed on the index page")
            continue

        name = DOCUMENTS[stem]
        url = urls[stem]
        pdf_path = os.path.join(PDF_DIR, f"CA Rules of Court - {name}.pdf")
        txt_path = os.path.join(RULES_DIR, f"CA Rules of Court - {name}.txt")

        print(f"Downloading {name} ...")
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            result = subprocess.run(
                ["curl", "-sL", "--fail", "--max-time", "300", "-o", tmp_path, url],
                capture_output=True, text=True,
            )
            if result.returncode != 0:
                print(f"  WARNING: download failed, keeping previous copy ({url})")
                continue
            if os.path.getsize(tmp_path) < 1024:
                print(f"  WARNING: suspiciously small download, keeping previous copy ({url})")
                continue

            try:
                text = extract_text(tmp_path)
            except RuntimeError as exc:
                print(f"  WARNING: {exc} -- keeping previous copy")
                continue

            header = (
                f"{'=' * 70}\n"
                f"  California Rules of Court\n"
                f"  {name}\n"
                f"{'=' * 70}\n\n"
                f"Source: Judicial Council of California\n"
                f"        {INDEX_URL}\n"
                f"        {url}\n\n"
                f"Rule and standard effective dates appear in the history note at the\n"
                f"end of each rule. Consult those, not this file's date, for currency.\n\n"
                f"{'=' * 70}\n\n"
            )

            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(header + text)
            os.replace(tmp_path, pdf_path)
            tmp_path = None

            size = os.path.getsize(txt_path)
            size_str = f"{size / 1048576:.1f}MB" if size > 1048576 else f"{size / 1024:.0f}KB"
            print(f"  -> {os.path.basename(txt_path)} ({size_str})")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

    print(f"\nDone. Text in {RULES_DIR}, source PDFs in {PDF_DIR}")


if __name__ == "__main__":
    sys.exit(main())
