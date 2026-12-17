"""A fixed Fabric Eventhouse query. No request fields enter the query or backend URL."""

import json
from . import review, fragments
from html import escape

HOST = "https://trd-m8qy428rfktfsr0gma.z1.kusto.fabric.microsoft.com"
DB = "CheckoutSDLC"


def query(dev):
    tag, terms = (
        ("Developer", "'bug','fix'")
        if dev
        else ("ProductOwner", "'story','acceptance'")
    )
    return f"""ReleaseMetadata
| where ReleaseKey == 'Checkout 4.2' and SourceSystem == 'AzureDevOps'
| where AccessTag == '{tag}' and Term in ({terms})
| where todatetime(CapturedUtc) <= now() and todatetime(ExpiresUtc) > now()
| project Term,RecordKey,ToolRoute,Relationships,SourceVersion,CapturedUtc,ExpiresUtc,CheckedUtc=now()
| take 3"""


def tool(name, description, **fields):
    return dict(
        name=name,
        description=description,
        inputSchema=dict(
            type="object",
            properties={
                k: dict(type="string", enum=[v]) if v else dict(type="integer")
                for k, v in fields.items()
            },
            required=list(fields),
            additionalProperties=False,
        ),
    )


def catalog(dev):
    tools = [
        tool(
            "resolve_checkout",
            "Read current Checkout 4.2 routing metadata from Fabric Eventhouse for the signed-in caller.",
        ),
        tool(
            "wit_work_item",
            "Read one authorized work item using the returned numeric id.",
            project="Checkout-Release",
            action="get",
            id=None,
        ),
    ]
    if dev:
        tools.append(
            tool(
                "repo_pull_request",
                "Read the authorized draft pull request.",
                project="Checkout-Release",
                action="get",
                repositoryId="refunds-api",
                pullRequestId=None,
            )
        )
    return dict(tools=tools)


def extended_catalog(dev):
    result = catalog(dev)
    result["tools"].append(
        tool(
            review.NAME,
            "Read live Fabric metadata and both authorized Azure DevOps sources in one read-only review. Returns no partial evidence.",
            **review.fields(dev),
        )
    )
    return result


def choose(fn):
    return (
        '((bool)context.Variables["engineering"] ? '
        + json.dumps(json.dumps(fn(True)))
        + " : "
        + json.dumps(json.dumps(fn(False)))
        + ")"
    )


def reply(expr):
    code = (
        """@{
    var msg=context.Request.Body.As<JObject>(preserveContent:true);
    var obj=new JObject();
    obj["jsonrpc"]="2.0";
    obj["id"]=msg["id"];
    """
        + expr
        + """
    return obj.ToString(Newtonsoft.Json.Formatting.None);
    }"""
    )
    return f"""<set-variable name="reply" value="{escape(code, quote=True)}"/><return-response><set-status code="200" reason="OK"/>
    <set-header name="Content-Type" exists-action="override"><value>application/json</value></set-header>
    <set-header name="Cache-Control" exists-action="override"><value>no-store</value></set-header>
    <set-body>@((string)context.Variables["reply"])</set-body></return-response>"""


def parts():
    return dict(
        catalog=reply('obj["result"]=JObject.Parse(' + choose(extended_catalog) + ");"),
        review=review.combined(reply),
    )


def routing(developer):
    body = choose(lambda dev: dict(db=DB, csl=query(dev)))
    listing = fragments.include("catalog", parts()["catalog"])
    rows = reply("""
    var r=(IResponse)context.Variables["metadata"];
    var result=new JObject();
    var part=new JObject();
    part["type"]="text";
    part["text"]="No verified Fabric route. HTTP "+r.StatusCode.ToString();
    result["isError"]=true;
    if(r.StatusCode==200){
        var data=r.Body.As<JObject>();
        var table=data["Tables"][0];
        var rows=(JArray)table["Rows"];
        if(data["error"]==null && rows.Count==2 && rows.All(row=>row is JArray && ((JArray)row).Count==8)){
            part["text"]="Fabric CheckoutSDLC ReleaseMetadata. Columns Term, RecordKey, ToolRoute, Relationships, SourceVersion, CapturedUtc, ExpiresUtc, CheckedUtc. Rows "+rows.ToString(Newtonsoft.Json.Formatting.None);
            result["isError"]=false;
        }
    }
    result["content"]=new JArray(part);
    obj["result"]=result;""")
    return f"""
<set-variable name="engineering" value='@(((Jwt)context.Variables["caller"]).Claims.GetValueOrDefault("oid","")=="{developer}")' />
<set-variable name="method" value='@((string)context.Request.Body.As&lt;JObject&gt;(preserveContent:true)["method"])' />
<set-variable name="review" value='@((string)context.Variables["method"]=="tools/call" &amp;&amp; (string)context.Request.Body.As&lt;JObject&gt;(preserveContent:true)["params"]["name"]=="{review.NAME}")'/>
<choose>
<when condition='@((string)context.Variables["method"]=="tools/list")'>{listing}</when>
<when condition='@((string)context.Variables["method"]=="tools/call" &amp;&amp; (string)context.Request.Body.As&lt;JObject&gt;(preserveContent:true)["params"]["name"]=="resolve_checkout" || (bool)context.Variables["review"])'>
<send-request mode="new" response-variable-name="metadata" timeout="45" ignore-error="false">
<set-url>{HOST}/v1/rest/query</set-url><set-method>POST</set-method>
<set-header name="Content-Type" exists-action="override"><value>application/json</value></set-header>
<set-body>@{escape(body, quote=False)}</set-body>
<authentication-managed-identity resource="https://kusto.kusto.windows.net" />
</send-request>
<choose><when condition='@((bool)context.Variables["review"])'>{fragments.include("review", parts()["review"])}</when></choose>
{rows}
</when>
</choose>"""
