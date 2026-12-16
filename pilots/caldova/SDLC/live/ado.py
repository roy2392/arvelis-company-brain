"""Caldova Checkout-Release only. Use the caller's Azure CLI session on every user path."""

from caldova.cloud import check, token, NoRedirect, DOMAIN
from caldova.delegated import get
from pathlib import Path
from urllib.request import Request, build_opener
from urllib.error import HTTPError
from urllib.parse import quote
import json

ORG = "caldova-sdlc-42017720"
PROJECT = "Checkout-Release"
BASE = f"https://dev.azure.com/{ORG}"
ROOT = Path(__file__).resolve().parents[1]
AUD = "499b84ac-1321-427f-aa17-267ca6975798"
ALIASES = ("AishaW", "KimR")


def request(path, alias=None, host="dev.azure.com", create=None):
    check(
        host in ("dev.azure.com", "vsaex.dev.azure.com", "vssps.dev.azure.com")
        and path.startswith("/")
        and ".." not in path,
        "Unexpected URL",
    )
    if alias is not None:
        check(
            alias in ALIASES
            and create is None
            and host == "dev.azure.com"
            and path.startswith("/" + PROJECT + "/_apis/"),
            "Unapproved caller request",
        )
    if create:
        check(
            host == "vsaex.dev.azure.com"
            and path == "/_apis/userentitlements"
            and alias is None,
            "No source writes",
        )
    t = token(AUD) if alias is None else get(alias, AUD)
    url = (
        f"https://{host}/{ORG}"
        + path
        + ("&" if "?" in path else "?")
        + "api-version=7.1"
    )
    headers = {
        "Authorization": "Bearer " + t,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-TFS-FedAuthRedirect": "Suppress",
    }
    req = Request(
        url, headers=headers, data=json.dumps(create).encode() if create else None
    )
    with build_opener(NoRedirect()).open(req, timeout=22) as r:
        check(not r.headers.get("x-ms-continuationtoken"), "Incomplete response")
        return json.load(r)


def overview():
    projects = request("/_apis/projects")["value"]
    check(
        len(projects) == 1
        and projects[0]["name"] == PROJECT
        and projects[0]["visibility"] == "private",
        "Check project boundary",
    )
    users = request("/_apis/userentitlements", host="vsaex.dev.azure.com")
    check(not users.get("continuationToken"), "Check pagination")
    return projects[0], users.get("items", users.get("value", []))


if __name__ == "__main__":
    p, m = overview()
    print(
        p["id"],
        len(m),
        [
            (
                u["user"]["principalName"].split("@")[0],
                u["accessLevel"]["accountLicenseType"],
            )
            for u in m
        ],
    )
    for repo in request("/" + PROJECT + "/_apis/git/repositories")["value"]:
        print(repo["name"], repo["id"])
    for u in m:
        print(list(u.keys()))
