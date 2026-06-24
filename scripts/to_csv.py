#!/usr/bin/env python3
"""Flatten jobs_compiled.json into jobs.csv (one row per job, HTML -> plain text)."""
import json, csv, re, html, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / "build"
SRC = BUILD / "jobs_compiled.json"
OUT = BUILD / "jobs.csv"

# HTML description/qualification/responsibility fields -> stripped to plain text
HTML_FIELDS = [
    "ExternalDescriptionStr", "CorporateDescriptionStr", "OrganizationDescriptionStr",
    "ShortDescriptionStr", "ExternalQualificationsStr", "InternalQualificationsStr",
    "InternalResponsibilitiesStr", "ExternalResponsibilitiesStr",
]

# scalar columns, in order
SCALAR = [
    "Id", "Title", "Category", "JobFunction", "JobFunctionCode", "RequisitionType",
    "PrimaryLocation", "PrimaryLocationCountry", "ExternalPostedStartDate",
    "ExternalPostedEndDate", "WorkplaceType", "HotJobFlag", "TrendingFlag",
    "RequisitionId", "JobGrade", "JobLevel", "JobSchedule", "JobShift", "WorkerType",
    "JobType", "NumberOfOpenings", "ContentLocale",
]

def strip_html(s):
    if not s:
        return ""
    # turn block/line breaks into newlines so text stays readable
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|tr|h[1-6])>", "\n", s)
    s = re.sub(r"(?i)<li[^>]*>", "- ", s)
    s = re.sub(r"<[^>]+>", "", s)          # drop remaining tags
    s = html.unescape(s)
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n\s*\n+", "\n\n", s)  # collapse blank runs
    return s.strip()

def main():
    d = json.loads(SRC.read_text())
    items = d["items"]

    # collect all flexfield prompts -> stable column set
    prompts = []
    for it in items:
        for f in (it.get("requisitionFlexFields") or []):
            p = f.get("Prompt")
            if p and p not in prompts:
                prompts.append(p)

    flex_cols = [f"flex: {p}" for p in prompts]
    extra_cols = ["JobUrl", "SecondaryLocations", "MediaURLs", "Latitude", "Longitude", "Skills"]
    header = SCALAR + flex_cols + HTML_FIELDS + extra_cols

    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for it in items:
            row = [it.get(k, "") for k in SCALAR]

            flex_map = {f.get("Prompt"): f.get("Value", "")
                        for f in (it.get("requisitionFlexFields") or [])}
            row += [flex_map.get(p, "") for p in prompts]

            row += [strip_html(it.get(k, "")) for k in HTML_FIELDS]

            jid = it.get("Id", "")
            job_url = f"https://careers.oracle.com/jobs/#en/sites/jobsearch/job/{jid}"
            sec = "; ".join(
                l.get("Name", "") for l in (it.get("secondaryLocations") or []))
            media = "; ".join(
                m.get("URL", "") for m in (it.get("media") or []))
            coords = (it.get("primaryLocationCoordinates") or [{}])[0]
            skills = "; ".join(
                (s.get("Name") or s.get("name") or "")
                for s in (it.get("skills") or []))
            row += [job_url, sec, media,
                    coords.get("Latitude", ""), coords.get("Longitude", ""), skills]

            w.writerow(row)

    print(f"Wrote {len(items)} rows x {len(header)} cols -> {OUT}")

if __name__ == "__main__":
    main()
