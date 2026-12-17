"""Build the routing snapshot from the approved private project, omitting bodies and titles."""

from .ado import *
from datetime import datetime, timezone, timedelta
import hashlib
from concurrent.futures import ThreadPoolExecutor

R = "Checkout 4.2"
P = "/" + PROJECT + "/_apis/"
G = P + "git/repositories/"
FIXTURES = ROOT / "pilot" / "confluence.json"
TYPES = {
    "releases": ("SoftwareRelease", "ReleaseId"),
    "repositories": ("Repository", "RepoId"),
    "work_items": ("WorkItem", "WorkId"),
    "pull_requests": ("PullRequest", "PullId"),
    "changes": ("CodeChange", "ChangeId"),
    "pages": ("KnowledgePage", "PageId"),
}
EDGES = [
    ("PartOfRelease", "repositories", "releases"),
    ("TracksRelease", "work_items", "releases"),
    ("TargetsRepository", "pull_requests", "repositories"),
    ("FixesBug", "pull_requests", "work_items"),
    ("IncludedInPull", "changes", "pull_requests"),
    ("DocumentsRelease", "pages", "releases"),
]
RULES = {
    "ReleaseEvidence": (
        "Require a current source read for each claim. A draft pull request or pending acceptance blocks rollout. Passing tests alone never authorize shipment.",
        ["SoftwareRelease", "WorkItem", "PullRequest"],
    ),
    "SourceAccess": (
        "Metadata and role tags only route requests. The source must authorize each read. Reject missing or stale evidence. Knowledge pages are local synthetic fixtures.",
        ["KnowledgePage", "Repository", "CodeChange"],
    ),
}


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def pr_version(pr):
    return digest(
        [
            pr["pullRequestId"],
            pr["status"],
            pr["isDraft"],
            pr["lastMergeSourceCommit"]["commitId"],
            pr["lastMergeTargetCommit"]["commitId"],
        ]
    )


def collect():
    spec = json.loads((ROOT / "azure.json").read_text())
    project, _ = overview()
    check(project["id"] == "be613ca4-e8f8-444c-805c-3899fdb2661e", "Unexpected project")
    paths = [
        P + "wit/workitems?ids=1,2,3&$expand=relations",
        G + "refunds-api/pullrequests/1",
        G + "refunds-api/pullrequests/1/workitems",
        G + "refunds-api/pullrequests/1/commits",
        G + "checkout-web/refs?filter=heads/main",
        G + "refunds-api/refs?filter=heads/main",
    ]
    with ThreadPoolExecutor(4) as pool:
        work, pr, linked, commits, web, api = pool.map(request, paths)
    check(
        pr["pullRequestId"] == 1
        and pr["lastMergeSourceCommit"]["commitId"] == spec["candidate"]
        and pr["isDraft"]
        and pr["status"] == "active",
        "Reconcile draft PR",
    )
    check(
        [str(i["id"]) for i in linked["value"]] == ["2"] and len(commits["value"]) == 2,
        "Reconcile links",
    )
    now = datetime.now(timezone.utc).replace(microsecond=0)
    data = {k: [] for k in TYPES}

    def add(table, id, term, source, version, access, route, **fk):
        data[table].append(
            {
                TYPES[table][1]: id,
                **fk,
                "Term": term,
                "SourceSystem": source,
                "SourceVersion": str(version),
                "AccessTag": access,
                "ToolRoute": route,
                "CapturedUtc": now.isoformat(),
                "ExpiresUtc": (now + timedelta(days=7)).isoformat(),
            }
        )

    ado = "AzureDevOps"
    add("releases", R, "release", "Pilot", "4.2", "Both", "resolve")
    for name, refs in [("checkout-web", web), ("refunds-api", api)]:
        (ref,) = refs["value"]
        check(ref["name"] == "refs/heads/main", "Wrong branch")
        add(
            "repositories",
            name,
            "repository",
            ado,
            ref["objectId"],
            "Developer",
            "read_repository",
            ReleaseId=R,
        )
    for i in sorted(work["value"], key=lambda k: k["id"]):
        n = i["id"]
        if n != 1:
            check(
                any(
                    r["rel"] == "System.LinkTypes.Hierarchy-Reverse"
                    and r["url"].endswith("/1")
                    for r in i["relations"]
                ),
                "Missing parent",
            )
        check(
            i["fields"]["System.WorkItemType"]
            == {1: "User Story", 2: "Bug", 3: "Task"}[n],
            "Changed type",
        )
        add(
            "work_items",
            str(n),
            {1: "story", 2: "bug", 3: "acceptance"}[n],
            ado,
            i["rev"],
            "Developer" if n == 2 else "ProductOwner",
            "read_work_item",
            ReleaseId=R,
        )
    add(
        "pull_requests",
        "PR1",
        "fix",
        ado,
        pr_version(pr),
        "Developer",
        "read_pull_request",
        RepoId="refunds-api",
        WorkId="2",
    )
    for c in commits["value"]:
        add(
            "changes",
            c["commitId"],
            "commit",
            ado,
            c["commitId"],
            "Developer",
            "read_change",
            PullId="PR1",
        )
    for k, item in json.loads(FIXTURES.read_text()).items():
        add(
            "pages",
            k,
            {"eng": "runbook", "uat": "checklist"}[k],
            "ConfluenceFixture",
            digest(item),
            "Developer" if k == "eng" else "ProductOwner",
            "read_page",
            ReleaseId=R,
        )
    validate(data)
    return data


def validate(data):
    check(
        set(data) == set(TYPES) and [len(data[t]) for t in TYPES] == [1, 2, 3, 1, 2, 2],
        "Unexpected counts",
    )
    for table, (_, pk) in TYPES.items():
        rows = data[table]
        check(
            len({r[pk] for r in rows}) == len(rows)
            and all(
                set(r) == set(rows[0])
                and all(isinstance(v, str) and v.strip() for v in r.values())
                for r in rows
            ),
            "Identity or schema mismatch",
        )
    for _, child, parent in EDGES:
        fk = TYPES[parent][1]
        check(
            all(c[fk] in {r[fk] for r in data[parent]} for c in data[child]),
            "Unresolved reference",
        )


def flatten(data):
    for t, rows in data.items():
        kind, pk = TYPES[t]
        for r in rows:
            links = "|".join(
                edge + "=" + r[TYPES[p][1]] for edge, c, p in EDGES if c == t
            )
            yield dict(
                EntityType=kind,
                RecordKey=r[pk],
                ReleaseKey=R,
                Relationships=links,
                **{
                    k: r[k]
                    for k in [
                        "Term",
                        "SourceSystem",
                        "SourceVersion",
                        "AccessTag",
                        "ToolRoute",
                        "CapturedUtc",
                        "ExpiresUtc",
                    ]
                },
            )


if __name__ == "__main__":
    data = collect()
    file = ROOT / "live" / "snapshot.json"
    with file.open("x") as f:
        json.dump(data, f, indent=2)
    print("Verified live metadata", len(list(flatten(data))), digest(data))
