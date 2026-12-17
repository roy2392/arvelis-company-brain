"""Positive and negative source tests, independent of model behavior."""

from .hosted import *
from .model import P, G, pr_version
from datetime import datetime, timezone


def verify(a):
    rows, fixture = routed(a)
    story = request(P + "wit/workitems?ids=1,2,3&fields=System.State", a)
    check(sorted(r["id"] for r in story["value"]) == [1, 2, 3], "Missing work item")
    for term, row in rows.items():
        if row["EntityType"] == "WorkItem":
            ok = any(
                str(r["id"]) == row["RecordKey"]
                and str(r["rev"]) == row["SourceVersion"]
                and r["fields"]["System.State"] == "New"
                for r in story["value"]
            )
            check(ok, "Changed work item")
    statuses = {"workItems": 200}
    for kind, path in [
        ("client", G + "checkout-web/refs?filter=heads/main"),
        ("api", G + "refunds-api/refs?filter=heads/main"),
        ("pullRequest", G + "refunds-api/pullrequests/1"),
    ]:
        try:
            rec = request(path, a)
            check(a == "AishaW", "Product owner repository exposure")
            if kind == "pullRequest":
                check(
                    pr_version(rec) == rows["fix"]["SourceVersion"] and rec["isDraft"],
                    "Stale PR",
                )
            else:
                check(
                    len(rec["value"]) == 1
                    and rec["value"][0]["name"] == "refs/heads/main",
                    "Missing main",
                )
            statuses[kind] = 200
        except HTTPError as e:
            check(a == "KimR" and e.code in (403, 404), "Unverified repository access")
            statuses[kind] = e.code
    print(a, statuses)
    return statuses


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        results = dict(zip(ALIASES, pool.map(verify, ALIASES)))
    (ROOT / "live" / "access.json").write_text(
        json.dumps(
            {"verifiedUtc": datetime.now(timezone.utc).isoformat(), "checks": results},
            indent=2,
        )
        + "\n"
    )
