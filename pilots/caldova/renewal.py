"""Read-only renewal replay over the pinned Arvelis synthetic cohort."""
import argparse
import csv
import hashlib
import io
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AS_OF = date(2026, 11, 4)
DAYS = [(AS_OF - timedelta(days=i)).isoformat() for i in reversed(range(7))]
QUARTERS = {
    "Q1 2027": ("2027-01-01", "2027-04-01"),
    "Q2 2027": ("2027-04-01", "2027-07-01"),
    "Q4 2026": (AS_OF.isoformat(), "2027-01-01"),
}
SCENARIO = "ARVELIS_SYNTHETIC_RETENTION_20261104_V1"


def read_snapshot(folder=ROOT / "data"):
    manifest = json.loads((folder / "manifest.json").read_text())
    if manifest["scenarioId"] != SCENARIO or manifest["createdForDate"] != AS_OF.isoformat():
        raise ValueError("Unexpected snapshot")
    result = {}
    for table in ("customer_accounts", "CUSTOMER_CONTRACTS", "CUSTOMER_HEALTH_DAILY", "RETENTION_SIGNALS"):
        name = table + ".csv"
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest["files"][name]:
            raise ValueError(f"Snapshot checksum mismatch in {name}")
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        for line, row in enumerate(rows, 2):
            if table != "customer_accounts" and (
                row["IS_SYNTHETIC"] != "True" or row["SCENARIO_ID"] != SCENARIO
                or row["SNAPSHOT_AT"][:10] != AS_OF.isoformat()
            ):
                raise ValueError(f"Unexpected source in {name} at line {line}")
            row["ref"] = f"{name}#L{line}"
        result[table] = rows
    return result


def unique(rows, *columns):
    """Identical replays count once. Conflicting keys stop the report."""
    index = {}
    for row in rows:
        key = tuple(row[col] for col in columns)
        if not all(key):
            raise ValueError(f"Empty key in {columns}")
        if key in index:
            if any(row[k] != v for k, v in index[key].items() if k != "ref"):
                raise ValueError(f"Conflicting {columns} for {key}")
        else:
            index[key] = row
    return index


def report(data, quarter="Q1 2027", scope="all", days=7):
    if quarter not in QUARTERS:
        raise ValueError("Unknown renewal quarter")
    result = dict(quarter=quarter, asOf=AS_OF.isoformat(), scenario=SCENARIO,
                  scope=scope, requestedDays=days, availableDays=7)
    problems = []
    if scope != "all":
        problems.append("Account owner and region are unavailable. Personal EMEA scope cannot be verified.")
    if days != 7:
        problems.append("Only seven daily observations per account are available, from 29 Oct to 4 Nov 2026.")
    if problems:
        return dict(result, status="unavailable", reasons=problems)

    start, end = QUARTERS[quarter]
    accounts = unique(data["customer_accounts"], "AccountId")
    contracts = unique(data["CUSTOMER_CONTRACTS"], "CONTRACT_ID")
    observations = unique(data["CUSTOMER_HEALTH_DAILY"], "ACCOUNT_ID", "OBSERVATION_DATE")
    signals = unique(data["RETENTION_SIGNALS"], "ACCOUNT_ID", "SIGNAL_DATE")
    groups = {}
    for c in contracts.values():
        if c["CONTRACT_STATUS"] != "Active" or not start <= c["RENEWAL_DATE"] < end:
            continue
        key = c["ACCOUNT_ID"]
        if (key,) not in accounts or c["CURRENCY"] != "USD" or int(c["ARR_USD"]) < 0:
            raise ValueError("Unmatched account or unsupported contract value")
        groups.setdefault(key, []).append(c)
    rows = []
    for key, items in groups.items():
        history = [observations.get((key, day)) for day in DAYS]
        if not all(history):
            problems.append(f"Incomplete daily usage for {key}. The total is withheld.")
            continue
        values = [int(h["ACTIVE_USERS"]) for h in history]
        if min(values) < 0:
            raise ValueError("Negative active users")
        signal = signals.get((key, AS_OF.isoformat()))
        items.sort(key=lambda c: (c["RENEWAL_DATE"], c["CONTRACT_ID"]))
        rows.append(dict(
            id=key, name=items[0]["ACCOUNT_NAME"], accountRef=accounts[key,]["ref"],
            contracts=[dict(id=c["CONTRACT_ID"], renewal=c["RENEWAL_DATE"],
                            arr=int(c["ARR_USD"]), ref=c["ref"]) for c in items],
            arr=sum(int(c["ARR_USD"]) for c in items),
            active=values, refs=[h["ref"] for h in history],
            signal=dict(text=signal["EVIDENCE_TEXT"], ref=signal["ref"]) if signal else None,
            change=values[-1]-values[0], declining=values[-1] < values[0],
        ))
    if problems:
        return dict(result, status="unavailable", reasons=problems)
    rows.sort(key=lambda r: (not r["declining"], -r["arr"], r["name"]))
    declines = [r for r in rows if r["declining"]]
    return dict(result, status="synthetic", dates=DAYS, rows=rows, count=len(rows),
                declining=len(declines), exposed=sum(r["arr"] for r in declines),
                total=sum(r["arr"] for r in rows))


def build():
    data = read_snapshot()
    snapshots = {q: report(data, q) for q in QUARTERS}
    if any(x["status"] != "synthetic" for x in snapshots.values()):
        raise ValueError("Cannot build with incomplete evidence")
    payload = dict(quarters=snapshots, full=report(data, scope="my-emea", days=90))
    safe = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    output = ROOT / "Renewal-Risk.html"
    page = (ROOT / "page.html").read_text().replace("/*DATA*/", safe)
    output.write_text(page, encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--quarter", choices=QUARTERS, default="Q1 2027")
    parser.add_argument("--scope", choices=["all", "my-emea"], default="all")
    parser.add_argument("--days", type=int, choices=[7, 90], default=7)
    args = parser.parse_args()
    if args.build:
        print(build())
    else:
        print(json.dumps(report(read_snapshot(), args.quarter, args.scope, args.days), indent=2))
