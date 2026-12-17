# California Rules of Court

Plain-text copies of the complete California Rules of Court, rebuilt nightly from the Judicial Council's own PDFs so that searching them locally returns current law.

## What's here

- **`rules/`** — extracted text, one file per title, standard, and appendix. This is what you search.
- **`pdf/`** — the source PDFs exactly as the Judicial Council published them, for when you need to see or cite the official pagination.
- **`update_crc.py`** — the updater.

Coverage is the full set: Titles 1 through 10, the Standards of Judicial Administration, the Ethics Standards for Neutral Arbitrators, and Appendices A through I.

## Why it works this way

The Judicial Council posts each title at a URL carrying a version suffix — `roc-title-3_3.pdf` today, `roc-title-3_4.pdf` after the next repost. Hardcoding those URLs guarantees silent staleness, so the updater discovers them from the index page each run and matches on the slug stem. Output filenames stay stable regardless.

Nothing run-dependent is written into the text files. There is no retrieval timestamp or run number, so a title the council hasn't touched rebuilds byte-identical and produces no diff. That is deliberate: it makes `git log --oneline -- rules/` an accurate record of when each rule actually changed.

Each run also makes one "Daily check" commit. It changes only the last line of this file, which gives the date and time of the last comparison with the source. The commit keeps the scheduled job alive: GitHub turns a scheduled workflow off in a public repository after 60 days with no repository activity. A "Rules updated" or "Source PDFs reposted" commit changes only `rules/` and `pdf/`; a "Daily check" commit changes only this file.

If a numbered title disappears from the index page, the run aborts rather than quietly writing a smaller corpus. A site redesign should be loud.

## Determining currency

Do not use a file's date to judge whether a rule is current. Each rule carries its own history note at the end — "Rule 3.1345 amended effective January 1, 2020" — and that is the authoritative statement of when it last changed. The rules are amended on a January 1 and July 1 cycle, with off-cycle amendments adopted by the Judicial Council throughout the year.

For anything going into a filing, confirm against the official source at <https://courts.ca.gov/forms-rules/rules-court>.

## Running it by hand

```bash
python3 update_crc.py
```

Requires `pdftotext` (`brew install poppler` on macOS). Takes about fifteen seconds.

## Related repositories

- **`california-codes`** — all 29 California statutory codes plus the Constitution, rebuilt nightly from leginfo bulk data.
- **`california-local-rules`** — local rules for all 58 counties, refreshed each January and July.

Note that a local clone does not update itself. Run `git pull` before relying on any of these.

---

Last checked against the Judicial Council source: not yet run with the daily check.
