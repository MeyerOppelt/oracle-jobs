#!/usr/bin/env python3
"""Fetch Oracle careers data for a keyword search.

Reads config from the repo-root .env (or real environment) and writes to ../build/:
  jobs_index.json     - raw job search index for the keyword
  jobs_compiled.json   - full detail record for every requisition in the index
  events_index.json    - raw events search index for the keyword

Config (.env):
  KEYWORD       search keyword              (default: SQL)
  SITE_NUMBER   careers site number         (default: CX_45001)
  LOCATION_ID   location facet id, optional (default: 300000000149325)
  DELAY         seconds between requests    (default: 0.4)
"""
import json, time, sys, os, urllib.parse, urllib.request, urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = ROOT / "build"
JOBS_INDEX = BUILD / "jobs_index.json"
JOBS_OUT = BUILD / "jobs_compiled.json"
EVENTS_OUT = BUILD / "events_index.json"


def load_dotenv(path=ROOT / ".env"):
    """Minimal .env loader: KEY=VALUE per line, # comments, optional quotes."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        os.environ.setdefault(k.strip(), v)


load_dotenv()
KEYWORD = os.environ.get("KEYWORD", "SQL")
SITE = os.environ.get("SITE_NUMBER", "CX_45001")
LOCATION_ID = os.environ.get("LOCATION_ID", "300000000149325")
DELAY = float(os.environ.get("DELAY", "0.4"))
MAX_RETRIES = 3

BASE = "https://eeho.fa.us2.oraclecloud.com/hcmRestApi/resources/latest"
JOBS_URL = f"{BASE}/recruitingCEJobRequisitions"
JOB_DETAIL_URL = f"{BASE}/recruitingCEJobRequisitionDetails"
EVENTS_URL = f"{BASE}/recruitingCEEvents"

HEADERS = {
    "Accept": "*/*",
    "Content-Type": "application/vnd.oracle.adf.resourceitem+json;charset=utf-8",
    "Origin": "https://careers.oracle.com",
    "Referer": "https://careers.oracle.com/",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36",
}


def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode())
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            last_err = e
            time.sleep(DELAY * attempt * 2)
    raise RuntimeError(f"failed after {MAX_RETRIES} retries: {last_err}")


def fetch_jobs_index():
    facets = ("LOCATIONS;WORK_LOCATIONS;WORKPLACE_TYPES;TITLES;CATEGORIES;"
              "ORGANIZATIONS;POSTING_DATES;FLEX_FIELDS")
    finder = (
        f"findReqs;siteNumber={SITE},facetsList={facets},limit=1000,"
        f'keyword="{KEYWORD}",locationId={LOCATION_ID},'
        f"selectedLocationsFacet={LOCATION_ID},sortBy=RELEVANCY"
    )
    qs = urllib.parse.urlencode(
        {"onlyData": "true",
         "expand": "requisitionList.secondaryLocations,flexFieldsFacet.values",
         "finder": finder}, safe='";=,.')
    return get(f"{JOBS_URL}?{qs}")


def extract_job_ids(index):
    ids, seen = [], set()
    for it in index["items"]:
        for r in (it.get("requisitionList") or []):
            if r["Id"] not in seen:
                seen.add(r["Id"]); ids.append(r["Id"])
    return ids


def fetch_job(job_id):
    finder = f'ById;Id="{job_id}",siteNumber={SITE}'
    qs = urllib.parse.urlencode(
        {"expand": "all", "onlyData": "true", "finder": finder}, safe='";=,')
    data = get(f"{JOB_DETAIL_URL}?{qs}")
    items = data.get("items") or []
    return items[0] if items else None


def fetch_events():
    finder = (
        f"findEvents;siteNumber={SITE},limit=1000,"
        "facetsList=START_DATES;LOCATIONS;EVENT_CATEGORIES;EVENT_FORMATS,"
        f'keyword="{KEYWORD}",lastSelectedFacet=LOCATIONS,'
        f"locationId={LOCATION_ID},selectedLocationsFacet={LOCATION_ID},"
        "sortBy=RELEVANCY"
    )
    qs = urllib.parse.urlencode({"onlyData": "true", "finder": finder}, safe='";=,')
    return get(f"{EVENTS_URL}?{qs}")


def main():
    BUILD.mkdir(exist_ok=True)
    print(f"Keyword='{KEYWORD}'  site={SITE}  locationId={LOCATION_ID}  delay={DELAY}s",
          file=sys.stderr)

    # --- Events index ---
    print("Fetching events index...", file=sys.stderr)
    events = fetch_events()
    EVENTS_OUT.write_text(json.dumps(events, indent=2))
    ev_count = sum(len(it.get("eventList") or []) for it in events.get("items", []))
    print(f"  {ev_count} event(s) -> {EVENTS_OUT.name}", file=sys.stderr)

    # --- Jobs index ---
    print("\nFetching jobs index...", file=sys.stderr)
    index = fetch_jobs_index()
    JOBS_INDEX.write_text(json.dumps(index, indent=2))
    ids = extract_job_ids(index)
    total = len(ids)
    print(f"  {total} requisitions -> {JOBS_INDEX.name}", file=sys.stderr)

    # --- Job details ---
    print(f"\nFetching {total} job detail records...", file=sys.stderr)
    compiled, failures = [], []
    for n, jid in enumerate(ids, 1):
        try:
            rec = fetch_job(jid)
            if rec is None:
                failures.append((jid, "no item returned (expired/unposted?)"))
                print(f"[{n}/{total}] {jid}  -- EMPTY", file=sys.stderr)
            else:
                compiled.append(rec)
                print(f"[{n}/{total}] {jid}  {rec.get('Title','')[:60]}", file=sys.stderr)
        except Exception as e:
            failures.append((jid, str(e)))
            print(f"[{n}/{total}] {jid}  -- ERROR: {e}", file=sys.stderr)
        time.sleep(DELAY)

    JOBS_OUT.write_text(json.dumps(
        {"keyword": KEYWORD, "count": len(compiled), "fetched_from": total,
         "items": compiled}, indent=2))
    print(f"\nWrote {len(compiled)} job records -> {JOBS_OUT.name}", file=sys.stderr)
    if failures:
        print(f"{len(failures)} failures:", file=sys.stderr)
        for jid, why in failures:
            print(f"  {jid}: {why}", file=sys.stderr)


if __name__ == "__main__":
    main()
