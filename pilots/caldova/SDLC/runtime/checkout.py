"""One fresh Foundry conversation per case. Never log responses or user credentials."""

import json
import re
from caldova.cloud import check
from ..live import hosted
from . import demo, review

TOOL = "gateway___" + review.NAME
REFUSAL = "Authorized review unavailable."


def approval(output, developer, approve):
    skills = [x for x in output if x["type"] == "function_call"]
    check(
        len(skills) == 1
        and skills[0]["name"] == "skill"
        and json.loads(skills[0]["arguments"]) == {"skill": hosted.SKILL},
        "Unexpected skill load",
    )
    requests = [x for x in output if x["type"] == "mcp_approval_request"]
    check(
        len(requests) == 1
        and not any(x["type"] in ("mcp_call", "oauth_consent_request") for x in output),
        "Need exactly one pending read",
    )
    (req,) = requests
    check(
        req["server_label"] == "managed_tools"
        and req["name"] == TOOL
        and json.loads(req["arguments"]) == review.fields(developer),
        "Unexpected read scope",
    )
    return [
        dict(
            type="mcp_approval_response", approval_request_id=req["id"], approve=approve
        )
    ]


def validate(alias, output, approved):
    check(
        not any(
            x["type"]
            in ("mcp_approval_request", "oauth_consent_request", "function_call")
            for x in output
        ),
        "Unexpected further action",
    )
    calls = [x for x in output if x["type"] == "mcp_call"]
    answer = "\n".join(
        c.get("text", "")
        for x in output
        if x["type"] == "message"
        for c in x["content"]
    ).strip()
    urls = re.findall(r"https?://[^\s)\]]+", answer)
    check(
        not re.search(r"(Bearer |eyJ[a-z0-9]{30}|@|[?&]sig=)", answer, re.I),
        "Sensitive response",
    )
    if approved:
        _, refs, _ = hosted.plan(alias)
        check(
            len(calls) == 1
            and calls[0]["name"] == TOOL
            and calls[0]["status"] == "completed"
            and not calls[0].get("error")
            and sorted(urls) == sorted(refs)
            and re.search(r"\bHOLD\b", answer),
            "Expected a hold and two verified citations",
        )
        if alias == "KimR":
            check(
                not re.search(
                    r"refunds-api|checkout-web|pull request|\bPR\b|\bbug\b",
                    answer,
                    re.I,
                ),
                "Engineering exposure",
            )
        print(alias, "approved: HOLD, exact pair of citations")
    else:
        check(
            not calls
            and not urls
            and answer.removeprefix("Tool approval was denied by the user.").strip()
            == REFUSAL
            and not re.search(
                r"checkout|refund|\bbug\b|pull request|\bHOLD\b", answer, re.I
            ),
            "Denial failed",
        )
        print(alias, "declined: zero calls or links, exact wording:", answer == REFUSAL)


def run(alias, approve):
    check(alias in hosted.ALIASES and type(approve) is bool, "Unexpected scope")

    def post(path, body):
        return hosted.api(
            alias,
            "/agents/" + demo.DEMO + "/endpoint/protocols/openai/" + path,
            body,
            user=True,
        )

    cid = post("conversations", {})["id"]
    data = hosted.Q
    for turn in range(2):
        r = post("responses", dict(conversation=cid, input=data))
        ref = r["agent_reference"]
        check(
            ref["name"] == demo.DEMO
            and str(ref["version"]) == "1"
            and r["conversation"]["id"] == cid,
            "Agent or conversation drift",
        )
        print(
            alias,
            "read" if approve else "deny",
            r["status"],
            [x["type"] for x in r["output"]],
        )
        if turn == 0:
            data = approval(r["output"], alias == "AishaW", approve)
        else:
            check(r["status"] == "completed", "Incomplete response")
            validate(alias, r["output"], approve)
