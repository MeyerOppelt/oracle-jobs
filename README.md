# oracle-jobs

Scrapes the public [Oracle careers](https://careers.oracle.com/) API for a keyword
search and compiles the results into JSON, CSV, and a self-contained, searchable
HTML page.

Hits three public endpoints (no auth required):

- `recruitingCEJobRequisitions` — the job search index for the keyword
- `recruitingCEJobRequisitionDetails` — full detail per requisition
- `recruitingCEEvents` — the events search index for the keyword

## Usage

```bash
cp .env.example .env      # then edit KEYWORD etc.
./run.sh                  # fetch -> CSV -> HTML, all in one go
open index.html           # browse/search/filter every job (no server needed)
```

`run.sh` orchestrates the three steps below; run them individually if you prefer:

```bash
python3 scripts/fetch.py      # -> build/{jobs_index,jobs_compiled,events_index}.json
python3 scripts/to_csv.py     # -> build/jobs.csv   (HTML stripped to plain text)
python3 scripts/make_html.py  # -> index.html       (repo root, self-contained browser)
```

No third-party dependencies — standard library only (Python 3.8+).

## Config (`.env`)

| Key           | Default              | Meaning                              |
|---------------|----------------------|--------------------------------------|
| `KEYWORD`     | `SQL`                | Search keyword                       |
| `SITE_NUMBER` | `CX_45001`           | Careers site number                  |
| `LOCATION_ID` | `300000000149325`    | Location facet id (US)               |
| `DELAY`       | `0.4`                | Seconds between requests (be polite) |

## Layout

```
.
├── run.sh             # one-shot orchestrator
├── index.html         # generated browser (repo root, committed)
├── scripts/
│   ├── fetch.py        # hit the Oracle careers API
│   ├── to_csv.py       # jobs_compiled.json -> jobs.csv
│   └── make_html.py    # jobs.csv -> index.html
└── build/             # raw data artifacts (gitignored)
    ├── jobs_index.json
    ├── jobs_compiled.json
    ├── events_index.json
    └── jobs.csv
```

`index.html` embeds its data inline, so the committed page is viewable on its own.
The raw JSON/CSV in `build/` is gitignored — clone, set a keyword, and regenerate.

## Notes

`fetch.py` is polite (serial, fixed delay, 3 retries) but does **not** honor
`Retry-After` on HTTP 429. Fine at this volume (dozens of jobs); harden the retry
path before cranking `DELAY` down or running unattended at scale.
