"""Read-only endpoint and tool discovery. Never store access tokens or session headers."""

import json
from urllib.request import build_opener, Request
from urllib.error import HTTPError
from caldova.cloud import NoRedirect, token, check
from caldova.delegated import get
from caldova.fabric import WS
from SDLC.live.ado import ROOT, ALIASES

INFO = json.loads((ROOT / "live/ontology.json").read_text())
OID = INFO["ontology"]
URL = f"https://api.fabric.microsoft.com/v1/mcp/dataPlane/workspaces/{WS}/items/{OID}/ontologyEndpoint"
PBI = "https://api.fabric.microsoft.com"


def discover():
    address = f"https://onelake.table.fabric.microsoft.com/api/v2/{WS}/{OID}/endpoints"
    req = Request(
        address,
        headers={
            "Authorization": "Bearer " + token("https://storage.azure.com"),
            "Accept": "application/json",
        },
    )
    with build_opener(NoRedirect).open(req, timeout=40) as res:
        data = json.load(res)
    print(
        "Endpoints",
        [
            (s.get("url", "").split("?")[0], s.get("auth", {}).get("audience"))
            for x in data["items"]
            for e in x["engines"]
            for s in e.get("mcpServers", [])
        ],
    )


def probe(alias=None, action=None, args=None):
    check(alias is None or alias in ALIASES, "Private user required")
    bearer = token(PBI) if alias is None else get(alias, PBI)
    headers = {
        "Authorization": "Bearer " + bearer,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "x-ms-fabric-skill": "fabriciq-ontology-cli",
    }

    def rpc(method, params, i):
        body = dict(jsonrpc="2.0", method=method, params=params)
        if i:
            body["id"] = i
        req = Request(URL, data=json.dumps(body).encode(), headers=headers)
        with build_opener(NoRedirect).open(req, timeout=60) as res:
            if "Mcp-Session-Id" in res.headers:
                headers["Mcp-Session-Id"] = res.headers["Mcp-Session-Id"]
            if not i:
                return
            if res.headers.get_content_type() == "text/event-stream":
                doc = next(json.loads(s[6:]) for s in res if s.startswith(b"data: "))
            else:
                doc = json.load(res)
            if "error" in doc:
                raise ValueError(
                    str(doc["error"].get("code"))
                    + " "
                    + str(doc["error"].get("message"))[:180]
                )
            return doc["result"]

    init = rpc(
        "initialize",
        dict(
            protocolVersion="2025-06-18",
            capabilities={},
            clientInfo={"name": "checkout-sdlc", "version": "1"},
        ),
        1,
    )
    headers["MCP-Protocol-Version"] = init["protocolVersion"]
    rpc("notifications/initialized", {}, None)
    tools = rpc("tools/list", {}, 2)["tools"]
    print(
        alias or "Setup",
        [(t["name"], list(t["inputSchema"].get("properties", {}))) for t in tools],
    )
    if action:
        return rpc("tools/call", dict(name=action, arguments=args), 3)
    return tools


if __name__ == "__main__":
    for fn in (discover, probe):
        try:
            fn()
        except HTTPError as e:
            try:
                b = json.load(e)
                print(
                    fn.__name__,
                    e.code,
                    b.get("errorCode"),
                    str(b.get("message", ""))[:110],
                )
            except ValueError:
                print(fn.__name__, e.code)
