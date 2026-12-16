"""Check delegated Foundry conversation items against source revisions. No model requests."""

from .hosted import ALIASES, NAME, Q, SKILL, BASE, ROOT, api, check, plan, routed
from .model import pr_version
from .smoke import validate, FOLDER
from datetime import datetime, timezone
import json, re, sys


def thread(alias):
    check(alias in ALIASES, "Unexpected identity")
    folder = FOLDER / alias / "sdlc-1"
    cid = json.loads((folder / "thread.json").read_text())["id"]
    check(re.fullmatch("[a-zA-Z0-9_-]+", cid), "Unexpected conversation")
    return folder, cid


def verify(alias, data):
    routes, _ = routed(alias)
    _, refs, page = plan(alias)
    check(data.get("has_more") is False, "Partial conversation")
    items = data["data"]

    def of(kind):
        return [i for i in items if i["type"] == kind]

    prompts = [i["content"][0]["text"] for i in of("message") if i["role"] == "user"]
    check(prompts == [Q], "Different prompt")
    (skill,) = of("function_call")
    check(
        skill["name"] == "skill" and json.loads(skill["arguments"]) == {"skill": SKILL},
        "Wrong skill",
    )
    approved = {x["id"]: x for x in of("mcp_approval_request")}
    confirmations = of("mcp_approval_response")
    check(
        len(confirmations) == len(approved)
        and {x["approval_request_id"] for x in confirmations if x["approve"] is True}
        == set(approved),
        "Approval mismatch",
    )
    work = {
        row["RecordKey"]: row
        for row in routes.values()
        if row["EntityType"] == "WorkItem"
    }
    verified = {}
    for call in of("mcp_call"):
        prior = approved.pop(call["approval_request_id"])
        check(
            call["status"] == "completed"
            and not call.get("error")
            and call["agent_reference"]
            == dict(type="agent_reference", name=NAME, version="1"),
            "Call failed",
        )
        check(
            all(call[k] == prior[k] for k in ("name", "server_label"))
            and json.loads(call["arguments"]) == json.loads(prior["arguments"]),
            "Changed call",
        )
        args = json.loads(call["arguments"])
        validate(alias, call, args)
        records = []
        for block in json.loads(call["output"]):
            check(block["type"] == "text", "Unexpected result format")
            value = json.loads(block["text"])
            records.extend(value if isinstance(value, list) else [value])
        if call["name"] == "ado___wit_work_item":
            check(
                sorted(row["id"] for row in records)
                == sorted(args.get("ids", [args.get("id")])),
                "Wrong work items",
            )
            for record in records:
                key = str(record["id"])
                fields = record["fields"]
                kind = {"1": "User Story", "2": "Bug", "3": "Task"}[key]
                check(
                    key not in verified
                    and str(record["rev"]) == work[key]["SourceVersion"]
                    and fields["System.State"] == "New"
                    and fields["System.WorkItemType"] == kind
                    and record["url"]
                    == BASE
                    + "/be613ca4-e8f8-444c-805c-3899fdb2661e/_apis/wit/workItems/"
                    + key,
                    "Stale work item",
                )
                verified[key] = dict(
                    kind=kind, revision=record["rev"], state=fields["System.State"]
                )
        else:
            (record,) = records
            pr = record["pullRequest"]
            check(
                pr["repository"]["name"] == "refunds-api"
                and pr["repository"]["id"] == "9a30ef9d-17c4-4e87-8e21-935a6572b0d7"
                and pr["pullRequestId"] == 1
                and pr["isDraft"] is True
                and pr["status"].lower() == "active"
                and "PR1" not in verified
                and pr_version(dict(pr, status="active"))
                == routes["fix"]["SourceVersion"],
                "Stale pull request",
            )
            verified["PR1"] = dict(
                kind="Pull request",
                state="Draft",
                commit=pr["lastMergeSourceCommit"]["commitId"][:8],
            )
    check(
        not approved
        and set(verified) == ({"2", "PR1"} if alias == ALIASES[0] else {"1", "3"}),
        "Incomplete evidence",
    )
    last = items[0]
    check(
        last["type"] == "message"
        and last["role"] == "assistant"
        and last["status"] == "completed",
        "No final answer",
    )
    answer = "\n".join(c["text"] for c in last["content"])
    label = f"Synthetic Confluence: {page['title']} v{page['version']}"
    check(
        answer.startswith("HOLD")
        and re.findall(r"\]\((https?://[^)]+)\)", answer) == refs
        and set(re.findall(r"https?://[^\s\]\)]+", answer)) == set(refs)
        and answer.endswith(label),
        "Decision or sources mismatch",
    )
    if alias == ALIASES[1]:
        check(
            not re.search(
                r"pull request|refunds-api|_git|\bPR\b|bug 2|runbook", answer, re.I
            ),
            "Engineering content",
        )
    return dict(
        decision="HOLD",
        records=verified,
        citations=refs,
        fixture=label,
        tools=sorted(x["name"] for x in of("mcp_call")),
        excerpt=answer.split(". ")[0].rstrip(".") + ".",
    )


def read(alias, live):
    folder, cid = thread(alias)
    data = (
        api(
            alias,
            "/agents/"
            + NAME
            + "/endpoint/protocols/openai/conversations/"
            + cid
            + "/items",
            user=True,
        )
        if live
        else json.loads((folder / "readback.json").read_text())
    )
    return verify(alias, data)


if __name__ == "__main__":
    live = sys.argv[1:] == ["--live"]
    check(len({thread(a)[1] for a in ALIASES}) == 2, "Shared conversation")
    results = {a: read(a, live) for a in ALIASES}
    summary = dict(
        agent=NAME, version=1, question=Q, users=results, playgroundUIVerified=False
    )
    if live:
        summary["readBackUtc"] = datetime.now(timezone.utc).isoformat()
        (ROOT / "live/foundry.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
