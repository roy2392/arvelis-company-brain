"""Separate read-only MCP proxy for Checkout-Release. Only the downstream service can authorize the final read."""

import json, sys, uuid, time
from html import escape
from urllib.error import HTTPError
from urllib.request import build_opener, Request
from caldova.gateway import SERVICE, VER, ARM, TAG, PUBLIC, ensure, call, NoRedirect
from caldova.cloud import TENANT, check, Failure
from caldova.fabric import principal_manifest
from SDLC.live.hosted import MICRO, TARGET
from .index import routing
from .review import gate
from .agents import PATH, GATEWAY, ALIASES

APIID = SERVICE + "/apis/checkout-source"
OP = APIID + "/operations/read-mcp"
RULE = OP + "/policies/policy"
MARK = "Caldova Checkout delegated reads v1"
DENY = "00000000-0000-0000-0000-000000000000"


def subjects():
    data = principal_manifest()
    check(data["tenant"] == TENANT, "Unexpected tenant")
    ids = [str(uuid.UUID(data["principals"][k])) for k in "AB"]
    check(len(set(ids)) == 2, "Unexpected caller")
    return ids


def policy(clients=None):
    developer, owner = subjects()
    appA, appB = (
        [str(uuid.UUID(clients[a])) for a in ALIASES] if clients else [DENY, DENY]
    )
    # Reject everything except two paired user+client identities and narrow read methods.
    caller_checks = """@{
    var jwt=(Jwt)context.Variables["caller"];
    var who=jwt.Claims.GetValueOrDefault("oid","");
    var client=jwt.Claims.GetValueOrDefault("azp",jwt.Claims.GetValueOrDefault("appid",""));
    var dev=who=="DEV_ID" && client=="DEV_APP";
    var owner=who=="PO_ID" && client=="PO_APP";
    if ((!dev && !owner) || client=="NIL") {return false;}
    var scopes=jwt.Claims.GetValueOrDefault("scp","").Split(' ');
    if (!scopes.Contains("wit.read") || scopes.Any(s=>s!="wit.read" && !(dev && s=="repos.read"))) {return false;}
    if (context.Request.Url.Query.Count!=0) {return false;}
    var msg=context.Request.Body.As<JObject>(preserveContent:true);
    if ((string)msg["jsonrpc"]!="2.0") {return false;}
    var method=(string)msg["method"];
"""
    handshake = '    if (method=="initialize" || method=="notifications/initialized" || method=="tools/list" || method=="ping") '
    call_checks = (
        """    if (method!="tools/call" || DateTime.UtcNow>=new DateTime(2026,12,23,9,47,31)) {return false;}
    var p=(JObject)msg["params"];
    var name=(string)p["name"];
    var args=(JObject)p["arguments"];
    if (name=="resolve_checkout") {return args==null || !args.Properties().Any();}
    if ((string)args["project"]!="Checkout-Release") {return false;}
"""
        + gate()
        + """    var action=(string)args["action"];
    if (name=="wit_work_item"){
        if (args.Properties().Any(x=>!new string[]{"project","action","id","ids","expand","fields"}.Contains(x.Name))) {return false;}
        var expand=((string)args["expand"]??"none").ToLowerInvariant();
        if (expand!="fields" && expand!="none") {return false;}
        if (action=="get" && args["ids"]==null && args["id"].Type==JTokenType.Integer){
            var id=(int)args["id"];
            return dev ? id==2 : id==1 || id==3;
        }
        if (action!="get_batch" || args["id"]!=null || !(args["ids"] is JArray)) {return false;}
        var ids=(JArray)args["ids"];
        return ids.Count>0 && ids.Count<=2 && ids.All(x=>x.Type==JTokenType.Integer && (dev ? (int)x==2 : (int)x==1 || (int)x==3));
    }
    if (name!="repo_pull_request" || !dev || !scopes.Contains("repos.read") || action!="get") {return false;}
    if (args.Properties().Any(x=>!new string[]{"project","action","repositoryId","pullRequestId","includeLabels","includeWorkItemRefs"}.Contains(x.Name))) {return false;}
    var repo=(string)args["repositoryId"];
    return args["pullRequestId"].Type==JTokenType.Integer && (int)args["pullRequestId"]==1 && (repo=="refunds-api" || repo=="9a30ef9d-17c4-4e87-8e21-935a6572b0d7");
    }"""
    )
    for token, value in [
        ("DEV_ID", developer),
        ("PO_ID", owner),
        ("DEV_APP", appA),
        ("PO_APP", appB),
        ("NIL", DENY),
    ]:
        caller_checks = caller_checks.replace(token, value)
    condition = caller_checks + handshake + "{return true;}\n" + call_checks
    # A request for an unsupported MCP method is a protocol error. Keep all
    # authorization failures separate. Neither branch can reach the backend.
    invalid_method = (
        caller_checks
        + handshake
        + '{return false;}\n    return method!="tools/call"; }'
    )
    return f"""<policies><inbound><base />
<validate-azure-ad-token tenant-id="{TENANT}" output-token-variable-name="caller" failed-validation-httpcode="401" failed-validation-error-message="Caldova delegated sign-in required">
<audiences><audience>{MICRO}</audience><audience>{MICRO[6:]}</audience></audiences>
</validate-azure-ad-token>
<set-variable name="permitted" value="{escape(condition, quote=True)}" />
<choose><when condition='@(!(bool)context.Variables["permitted"])'>
<choose><when condition="{escape(invalid_method, quote=True)}"><return-response><set-status code="422" reason="Unsupported MCP method" /></return-response></when></choose>
<return-response><set-status code="403" reason="Outside release review" /></return-response></when></choose>
{routing(developer)}
<set-backend-service base-url="https://mcp.dev.azure.com" />
<rewrite-uri template="{TARGET.split(".com")[1]}" copy-unmatched-params="false" />
<set-header name="Cookie" exists-action="delete" />
<set-header name="Ocp-Apim-Subscription-Key" exists-action="delete" />
<set-header name="Proxy-Authorization" exists-action="delete" />
<set-body>@{{
var body=context.Request.Body.As&lt;JObject&gt;(preserveContent:true);
var p=body["params"] as JObject;
if (p!=null) {{
var meta=p["_meta"] as JObject;
if (meta!=null) {{meta.Remove("io.modelcontextprotocol/clientInfo");}}
}}
return body.ToString(Newtonsoft.Json.Formatting.None);
}}</set-body>
</inbound><backend><forward-request follow-redirects="false" buffer-response="false" timeout="55" /></backend>
<outbound><base /><set-header name="Cache-Control" exists-action="override"><value>no-store</value></set-header></outbound>
<on-error><choose><when condition='@(context.LastError.Source=="validate-azure-ad-token")'><return-response><set-status code="401" reason="Authentication required" /><set-header name="WWW-Authenticate" exists-action="override"><value>Bearer</value></set-header></return-response></when></choose><return-response><set-status code="403" reason="Request denied" /></return-response></on-error></policies>"""


def deploy(clients=None):
    svc = call(ARM, SERVICE + VER)
    check(
        svc["tags"] == TAG
        and svc["properties"]["gatewayUrl"] == PUBLIC
        and svc["sku"]["name"] == "Consumption",
        "Wrong gateway",
    )
    from .fragments import ensure_fragments

    ensure_fragments(True)
    a = ensure(
        APIID,
        dict(
            displayName=MARK, path=PATH, protocols=["https"], subscriptionRequired=False
        ),
        True,
    )
    check(
        a["displayName"] == MARK
        and a["path"] == PATH
        and a["protocols"] == ["https"]
        and not a.get("serviceUrl")
        and a["subscriptionRequired"] == False,
        "Gateway drift",
    )
    o = ensure(OP, dict(displayName=MARK, method="POST", urlTemplate="/mcp"), True)
    check(
        o["displayName"] == MARK
        and o["urlTemplate"] == "/mcp"
        and o["method"] == "POST",
        "Operation drift",
    )
    old = call(ARM, RULE + VER + "&format=rawxml", optional=True)
    if old:
        previous = old["properties"]["value"]
        check(
            "Outside release review" in previous
            and TENANT in previous
            and (
                DENY in previous
                or clients
                and all(v in previous for v in clients.values())
            ),
            "Policy changed",
        )
    call(
        ARM,
        RULE + VER,
        {"properties": {"format": "rawxml", "value": policy(clients)}},
        "PUT",
        headers={"If-Match": "*"} if old else {"If-None-Match": "*"},
    )
    actual = call(ARM, RULE + VER + "&format=rawxml")["properties"]["value"]
    check(
        all(
            s in actual
            for s in (
                TENANT,
                "wit.read",
                "repos.read",
                "Outside release review",
                "Checkout-Release",
                *subjects(),
                *(clients.values() if clients else [DENY]),
            )
        ),
        "Policy not verified",
    )
    for _ in range(8):
        try:
            with build_opener(NoRedirect).open(
                Request(
                    GATEWAY,
                    b'{"jsonrpc":"2.0","method":"tools/list","id":1}',
                    {"Content-Type": "application/json"},
                ),
                timeout=20,
            ):
                raise ValueError("Unexpected anonymous response")
        except HTTPError as e:
            if e.code in (401, 403):
                print("Gateway policy verified, anonymous status", e.code)
                return
            print("Propagation", e.code)
            time.sleep(5)
    raise ValueError("Gateway not ready")


if __name__ == "__main__" and sys.argv[1:] == ["stage"]:
    try:
        deploy()
    except Failure as e:
        print(e, e.message[:640])
        sys.exit(1)
