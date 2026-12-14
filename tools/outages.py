"""Dropout: the log of major outages and breaches at the services people build on.

The page shows docs/data/outages.json. Candidates come from each service's own public status feed; the text of an
entry is written by an editor from the official updates (and from opened news reports where a service has no feed).

  python tools/outages.py collect [--days 3]        # writes state/tmp/outages_pending.json; also closes finished entries
  python tools/outages.py apply --file entries.json # adds entries, or updates those whose id already exists
  python tools/outages.py check                     # must report 0 errors
  python tools/outages.py list

What gets in: incidents the service itself rates major or critical, or that the press reported widely. Short blips,
slowdowns in one small feature, and planned maintenance stay out; put their feed ids in state/outages_skipped.json
(apply does this for rows with "skip": true).

entries.json is a list of:
  service   id from SERVICES below
  title     what broke, in plain words, no claim beyond the source
  what      2 to 4 sentences: what failed, who was hit, how it was fixed
  started, ended   UTC ISO times from the status page; ended is null while it is still open
  cause     one of CAUSES; "unknown" unless the service (or a named report) says why
  cause_note  one sentence on the cause, attributed
  impact    critical or major
  todo      what users should do now, only if the source says so; else ""
  story     id of a story on this site about it, or null
  sources   [{title, url, name, kind}], official page first
  name      only for service "other": the company, for example "Meta"
  time_note  only if needed: one short sentence when a time is approximate
  day_only  true when sources disagree on the times: the page then shows the date and no duration (say why in time_note)
  feed_id   the id from the pending file ("service:incident"), or null when there was no feed entry
Then run python tools/bundle_data.py. Azure and Microsoft 365 have no usable feed of past incidents: read
https://azure.status.microsoft/en-us/status/history/ and the press for those.
"""
import argparse
import gzip
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import store  # noqa: E402

DATA = ROOT / "docs" / "data" / "outages.json"
PENDING = ROOT / "state" / "tmp" / "outages_pending.json"
SKIPPED = ROOT / "state" / "outages_skipped.json"
DASHES = ("—", "–", " -- ")
CAUSES = {"fault": "Technical fault", "change": "Bad update or change", "capacity": "Overload", "breach": "Security breach",
          "attack": "Attack", "upstream": "A service it relies on failed", "unknown": "Cause not disclosed"}
# id: name, status page for readers, feed for the collector (None: no usable feed), feed type
SERVICES = {
    "azure": ("Microsoft Azure", "https://azure.status.microsoft/en-us/status/history/", None, None),
    "m365": ("Microsoft 365", "https://status.cloud.microsoft/", None, None),
    "aws": ("AWS", "https://health.aws.amazon.com/health/status", "https://history-events-us-east-1-prod.s3.amazonaws.com/historyevents.json", "aws"),
    "gcp": ("Google Cloud", "https://status.cloud.google.com/summary", "https://status.cloud.google.com/incidents.json", "gcp"),
    "cloudflare": ("Cloudflare", "https://www.cloudflarestatus.com/history",
                   "https://www.cloudflarestatus.com/api/v2/incidents.json", "statuspage"),
    "github": ("GitHub", "https://www.githubstatus.com/history", "https://www.githubstatus.com/api/v2/incidents.json", "statuspage"),
    "hashicorp": ("Terraform and HashiCorp", "https://status.hashicorp.com/history",
                  "https://status.hashicorp.com/api/v2/incidents.json", "statuspage"),
    "openai": ("OpenAI", "https://status.openai.com/history", "https://status.openai.com/api/v2/incidents.json", "statuspage"),
    "claude": ("Claude", "https://status.claude.com/history", "https://status.claude.com/api/v2/incidents.json", "statuspage"),
    "other": ("Other services", "", None, None),
}


def iso(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (attention-span status reader)"})
    raw = urllib.request.urlopen(req, timeout=40).read()
    return (gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8-sig", "replace")


def clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()


def incidents(sid):
    """One list of plain records per service, whatever its feed looks like."""
    _, _, url, kind = SERVICES[sid]
    if kind == "statuspage":
        for i in json.loads(get(url))["incidents"]:
            ups = sorted(i.get("incident_updates") or [], key=lambda u: u.get("created_at") or "")
            yield {"feed_id": f"{sid}:{i['id']}", "service": sid, "title": i["name"], "impact": i.get("impact") or "none",
                   "started": iso(parse(i.get("started_at") or i["created_at"])),
                   "ended": iso(parse(i["resolved_at"])) if i.get("resolved_at") else None, "status": i.get("status"),
                   "url": url.split("/api/")[0] + "/incidents/" + i["id"], "parts": [c["name"] for c in i.get("components") or []][:12],
                   "updates": [f"{(u.get('created_at') or '')[:16]} {u.get('status')}: {clean(u.get('body'))}" for u in ups]}
    elif kind == "gcp":
        for i in json.loads(get(url)):
            yield {"feed_id": f"gcp:{i['id']}", "service": sid, "title": clean(i.get("external_desc"))[:200],
                   "impact": {"high": "critical", "medium": "major"}.get(i.get("severity"), "minor"),
                   "started": iso(parse(i["begin"])), "ended": iso(parse(i["end"])) if i.get("end") else None,
                   "status": (i.get("most_recent_update") or {}).get("status"),
                   "url": "https://status.cloud.google.com/" + i.get("uri", ""),
                   "parts": [p["title"] for p in i.get("affected_products") or []][:12],
                   "updates": [clean(u.get("text"))[:1500] for u in reversed(i.get("updates") or [])]}
    elif kind == "aws":  # past events by service and region; AWS gives no severity, so an editor decides what is major
        for events in json.loads(get(url)).values():
            for x in events:
                log = sorted(x.get("event_log") or [], key=lambda u: int(u["timestamp"]))
                when = lambda n: iso(datetime.fromtimestamp(int(n), timezone.utc))  # noqa: E731
                done = bool(log) and str(log[-1].get("status")) == "0"
                yield {"feed_id": "aws:" + x["arn"].rsplit("/", 1)[-1], "service": sid, "title": clean(x.get("summary")),
                       "impact": "unrated", "started": when(x["date"]), "ended": when(log[-1]["timestamp"]) if done else None,
                       "status": x.get("status"), "url": SERVICES[sid][1],
                       "parts": [v["service_name"] for v in (x.get("impacted_services") or {}).values()][:12],
                       "updates": [f"{when(u['timestamp'])[:16]} {clean(u.get('message'))[:1500]}" for u in log]}


def load():
    d = store.read(DATA, {"updated_at": "", "services": [], "causes": {}, "entries": []})
    return d


def save(d):
    d["updated_at"] = iso(datetime.now(timezone.utc))
    d["services"] = [{"id": k, "name": v[0], "status_url": v[1]} for k, v in SERVICES.items()]
    d["causes"] = CAUSES
    d["entries"].sort(key=lambda x: x["started"], reverse=True)
    store.write(DATA, d)


def cmd_collect(a):
    since = iso(datetime.now(timezone.utc) - timedelta(days=a.days))
    d, skipped = load(), set(store.read(SKIPPED, []))
    by_feed = {x["feed_id"]: x for x in d["entries"] if x.get("feed_id")}
    rows, closed, failed = [], 0, []
    for sid, s in SERVICES.items():
        if not s[2]:
            continue
        try:
            found = list(incidents(sid))
        except Exception as exc:  # noqa: BLE001  one broken feed must not stop the others
            failed.append(f"{sid}: {type(exc).__name__}: {exc}")
            continue
        for i in found:
            old = by_feed.get(i["feed_id"])
            if old:
                if i["ended"] and not old.get("ended"):
                    old["ended"], closed = i["ended"], closed + 1
                    print(f"   closed {old['id']} at {i['ended']}: reread its text")
                continue
            if i["feed_id"] in skipped or i["impact"] in ("none", "minor", "maintenance"):
                continue
            if i["started"] >= since or not i["ended"] and i["impact"] != "unrated":
                rows.append(i)
        print(f"   {s[0]}: {len(found)} in the feed, oldest {min((i['started'][:10] for i in found), default='none')}")
    if len(failed) < sum(1 for s in SERVICES.values() if s[2]):
        save(d)  # also moves the "last checked" time on the page
    PENDING.parent.mkdir(parents=True, exist_ok=True)
    PENDING.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for f in failed:
        print("   FEED FAILED", f)
    print(f"{len(rows)} incidents to judge: {PENDING.relative_to(ROOT)}; {closed} entries closed")
    print("still open here:", [x["id"] for x in d["entries"] if not x.get("ended")] or "none")


def cmd_apply(a):
    d = load()
    by_id, skipped = {x["id"]: x for x in d["entries"]}, set(store.read(SKIPPED, []))
    now = iso(datetime.now(timezone.utc))
    for r in json.loads(Path(a.file).read_text(encoding="utf-8")):
        if r.get("skip"):
            skipped.add(r["feed_id"])
            continue
        r.setdefault("id", f"{r['started'][:10]}-{r['service']}-{store.slug(r['title'], 40)}")
        x = by_id.get(r["id"]) or {"id": r["id"], "added": now}
        x.update({k: v for k, v in r.items() if k != "id"})
        for k, v in (("ended", None), ("todo", ""), ("story", None), ("feed_id", None), ("cause_note", "")):
            x.setdefault(k, v)
        x["updated"] = now
        by_id[r["id"]] = x
    d["entries"] = list(by_id.values())
    save(d)
    SKIPPED.write_text(json.dumps(sorted(skipped), indent=1) + "\n", encoding="utf-8")
    cmd_check(a)


def cmd_check(_):
    d, errors = load(), []
    stories = set()
    for f in (ROOT / "docs" / "data" / "editions").glob("20*.json"):
        stories |= {s["id"] for e in store.read(f, {"editions": {}})["editions"].values() for s in e["stories"]}
    seen = set()
    for x in d["entries"]:
        n = x["id"]
        if n in seen:
            errors.append(f"{n}: duplicate id")
        seen.add(n)
        for f in ("service", "title", "what", "started", "cause", "impact", "sources"):
            if not x.get(f):
                errors.append(f"{n}: missing {f}")
        if x.get("service") not in SERVICES or x.get("cause") not in CAUSES or x.get("impact") not in ("critical", "major"):
            errors.append(f"{n}: unknown service, cause or impact")
        if x.get("service") == "other" and not x.get("name"):
            errors.append(f"{n}: service other needs a name")
        if any(c in json.dumps(x, ensure_ascii=False) for c in DASHES):
            errors.append(f"{n}: long dash")
        if x.get("ended") and x["ended"] < x["started"]:
            errors.append(f"{n}: ends before it starts")
        if x.get("started", "") > iso(datetime.now(timezone.utc)):
            errors.append(f"{n}: starts in the future")
        if x.get("story") and x["story"] not in stories:
            errors.append(f"{n}: no such story {x['story']}")
        if x.get("cause") not in (None, "unknown") and not x.get("cause_note"):
            errors.append(f"{n}: a cause needs a cause_note saying who gave it")
        for s in x.get("sources") or []:
            if not re.match(r"https://[^/]+/.+", s.get("url", "")) or re.search(r"techmeme|//(www\.)?(x|twitter)\.com|downdetector", s["url"]):
                errors.append(f"{n}: unusable source {s.get('url')}")
    for e in errors:
        print("ERROR", e)
    print(f"check outages: {len(d['entries'])} entries, {sum(not x.get('ended') for x in d['entries'])} open, {len(errors)} errors")
    sys.exit(1 if errors else 0)


def cmd_list(_):
    for x in load()["entries"]:
        print(x["started"][:16], "open" if not x.get("ended") else "done", x["service"], "|", x["title"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("collect").add_argument("--days", type=int, default=3)
    sub.add_parser("apply").add_argument("--file", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    a = ap.parse_args()
    {"collect": cmd_collect, "apply": cmd_apply, "check": cmd_check, "list": cmd_list}[a.cmd](a)


if __name__ == "__main__":
    main()
