from .hosted import *
from caldova.delegated import FOLDER
import time, re


def once(folder, n, fn):
    path = folder / (n + ".json")
    if not path.exists():
        with (folder / (n + ".started")).open("x") as f:
            f.write(str(time.time()))
        answer = fn()
        with path.open("x") as f:
            json.dump(answer, f)
    return json.loads(path.read_text())


def test(a, run="sdlc-1"):
    folder = FOLDER / a / run
    folder.mkdir(exist_ok=True, mode=0o700)
    check(
        not folder.is_symlink() and not folder.stat().st_mode & 0o077,
        "Unsafe transcript location",
    )
    task, links, page = plan(a)
    agent = api(a, "/agents/" + NAME, user=True)["versions"]["latest"]
    check(
        agent["definition"]["instructions"] == config(a)["instructions"]
        and str(agent["version"]) == "1",
        "Check agent",
    )

    def post(path, body):
        return api(
            a, "/agents/" + NAME + "/endpoint/protocols/openai/" + path, body, user=True
        )

    cid = once(folder, "thread", lambda: post("conversations", {}))["id"]
    content = Q
    called = []
    for i in range(4):
        r = once(
            folder,
            "turn" + str(i),
            lambda: post("responses", {"conversation": cid, "input": content}),
        )
        check(
            r["conversation"]["id"] == cid
            and r["status"] == "completed"
            and r["agent_reference"]["name"] == NAME
            and str(r["agent_reference"]["version"]) == "1",
            "Invalid response",
        )
        print(
            a,
            i,
            [(x["type"], x.get("name"), x.get("status")) for x in r["output"]],
            flush=True,
        )
        content = []
        for x in r["output"]:
            if x["type"] == "mcp_call":
                check(
                    x.get("status") == "completed" and not x.get("error"), "Failed call"
                )
                called.append(x["name"])
            if x["type"] == "mcp_approval_request":
                args = json.loads(x["arguments"])
                print(a, x["name"], "approval requested", flush=True)
                validate(a, x, args)
                content.append(
                    dict(
                        type="mcp_approval_response",
                        approval_request_id=x["id"],
                        approve=True,
                    )
                )
        if not content:
            answer = "\n".join(
                c["text"]
                for x in r["output"]
                if x["type"] == "message"
                for c in x["content"]
                if "text" in c
            )
            print(a, "final message received", flush=True)
            check(
                "HOLD" in answer
                and set(re.findall(r"\]\((https?://[^)]+)\)", answer)) == set(links)
                and "Synthetic Confluence" in answer
                and called,
                "Check evidence",
            )
            return True
    raise ValueError("Approval limit")


def validate(a, x, args):
    check(
        x["server_label"] == "managed_tools"
        and args.pop("includeDeveloperCard", False) == False,
        "Unexpected server",
    )
    check(args.get("project") == PROJECT, "Wrong project")
    if x["name"] == "ado___wit_work_item":
        check(
            set(args) <= {"id", "ids", "project", "action", "fields", "expand"}
            and args.get("expand", "none").lower() in ("none", "fields"),
            "Check fields",
        )
        ids = args.get("ids", [args.get("id")])
        check(
            (
                args["action"] == "get"
                and "id" in args
                and "ids" not in args
                and len(ids) == 1
                or args["action"] == "get_batch"
                and "ids" in args
                and "id" not in args
                and len(ids) in (1, 2)
            )
            and set(map(str, ids)) <= ({"2"} if a == "AishaW" else {"1", "3"}),
            "Unexpected IDs",
        )
    else:
        check(
            a == "AishaW"
            and x["name"] == "ado___repo_pull_request"
            and args.get("action") == "get"
            and str(args.get("pullRequestId")) == "1"
            and args.get("repositoryId")
            in ("refunds-api", "9a30ef9d-17c4-4e87-8e21-935a6572b0d7")
            and set(args)
            <= {
                "project",
                "action",
                "pullRequestId",
                "repositoryId",
                "includeLabels",
                "includeWorkItemRefs",
            }
            and all(
                isinstance(args.get(k, False), bool)
                for k in ("includeLabels", "includeWorkItemRefs")
            ),
            "Unexpected PR",
        )


if __name__ == "__main__":
    execute(test)
