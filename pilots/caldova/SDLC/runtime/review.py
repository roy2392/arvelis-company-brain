"""One explicitly approved read. Authorize at ingress, resolve in Fabric and read both records as the caller."""

import json
from html import escape
from SDLC.live.hosted import TARGET, PROJECT, ORG

NAME = "read_checkout_review"
RELEASE = "Checkout 4.2"
DEV = "Fabric metadata, Bug 2 and refunds-api draft PR 1"
OWNER = "Fabric metadata, Story 1 and acceptance Task 3"


def fields(dev):
    return dict(project=PROJECT, release=RELEASE, reads=DEV if dev else OWNER)


def gate():
    return f"""
    if (name=="{NAME}") {{
        return args.Properties().Count()==3 && (string)args["release"]=="{RELEASE}"
          && (string)args["reads"]==(dev ? "{DEV}" : "{OWNER}")
          && (!dev || scopes.Contains("repos.read"));
    }}
"""


def var(key, expr):
    return f'<set-variable name="{key}" value="{escape(expr, quote=True)}" />'


def fail_if(condition, reply, reason):
    error = reply(
        'obj["result"]=JObject.Parse('
        + json.dumps(
            json.dumps(
                dict(
                    isError=True,
                    content=[dict(type="text", text="Review unavailable: " + reason)],
                )
            )
        )
        + ");"
    )
    return f'<choose><when condition="{escape("@(" + condition + ")", quote=True)}">{error}</when></choose>'


def fetch(slot):
    # Only the authenticated gateway request supplies the user credential. No client URLs, KQL, arbitrary headers or arguments.
    seq = "first" if slot == 0 else "second"
    prepare = """@{
    var rows=JArray.Parse((string)context.Variables["routes"]);
    var row=rows[SLOT];
    var pr=(string)row[0]=="fix";
    var args=new JObject();
    args["project"]="Checkout-Release";
    args["action"]="get";
    if(pr){
        args["repositoryId"]="refunds-api";
        args["pullRequestId"]=int.Parse(((string)row[1]).Substring(2));
    }else{args["id"]=int.Parse((string)row[1]);}
    var p=new JObject();
    p["name"]=pr ? "repo_pull_request" : "wit_work_item";
    p["arguments"]=args;
    var rpc=new JObject();
    rpc["jsonrpc"]="2.0";
    rpc["method"]="tools/call";
    rpc["id"]=(string)context.Variables["SEQId"];
    rpc["params"]=p;
    return rpc.ToString(Newtonsoft.Json.Formatting.None);
    }""".replace("SLOT", str(slot)).replace("SEQ", seq)
    # Same session as initialize. A separate request ID prevents mixing replies.
    return f"""
{var(seq + "Id", '@(Guid.NewGuid().ToString("N"))')}
<send-request mode="new" response-variable-name="{seq}Reply" timeout="20" ignore-error="true">
<set-url>{TARGET}</set-url><set-method>POST</set-method>
<set-header name="Authorization" exists-action="override"><value>@(context.Request.Headers.GetValueOrDefault("Authorization",""))</value></set-header>
<set-header name="Content-Type" exists-action="override"><value>application/json</value></set-header>
<set-header name="Accept" exists-action="override"><value>application/json, text/event-stream</value></set-header>
<set-header name="Mcp-Session-Id" exists-action="override"><value>@(context.Request.Headers.GetValueOrDefault("Mcp-Session-Id",""))</value></set-header>
<set-header name="MCP-Protocol-Version" exists-action="override"><value>@(context.Request.Headers.GetValueOrDefault("MCP-Protocol-Version","2025-11-25"))</value></set-header>
<set-body>{escape(prepare, quote=False)}</set-body>
</send-request>"""


def project(slot):
    seq = "first" if slot == 0 else "second"
    # Never expose raw headers, identity objects, other links or partial evidence.
    code = (
        r"""@{
    var r=(IResponse)context.Variables["SEQReply"];
    if(r==null || r.StatusCode!=200){return "";}
    var raw=r.Body.As<string>().Trim();
    var expected=(string)context.Variables["SEQId"];
    JObject msg=null;
    if(raw.StartsWith("{")){msg=JObject.Parse(raw);}
    else{
        foreach(var line in raw.Split('\n')){
            if(line.StartsWith("data:")){
                var entry=JObject.Parse(line.Substring(5).Trim());
                if((string)entry["id"]==expected){msg=entry;break;}
            }
        }
    }
    if(msg==null || (string)msg["id"]!=expected || msg["error"]!=null){return "";}
    var result=msg["result"] as JObject;
    if(result==null || (bool?)result["isError"]==true){return "";}
    var parts=result["content"] as JArray;
    if(parts==null || parts.Count!=1 || (string)parts[0]["type"]!="text"){return "";}
    var record=JObject.Parse((string)parts[0]["text"]);
    var row=JArray.Parse((string)context.Variables["routes"])[SLOT];
    var doc=new JObject();
    doc["term"]=row[0];
    doc["record"]=row[1];
    doc["version"]=row[4];
    if((string)row[0]=="fix"){
        var pr=record["pullRequest"] as JObject ?? record;
        if(pr["repository"]==null || pr["status"]==null || pr["lastMergeSourceCommit"]==null || pr["lastMergeTargetCommit"]==null){return "";}
        if(!(bool)context.Variables["engineering"] || (int)pr["pullRequestId"]!=1 || (string)pr["repository"]["id"]!="9a30ef9d-17c4-4e87-8e21-935a6572b0d7" || (bool)pr["isDraft"]!=true){return "";}
        var version=new JArray(1,((string)pr["status"]).ToLowerInvariant(),true,(string)pr["lastMergeSourceCommit"]["commitId"],(string)pr["lastMergeTargetCommit"]["commitId"]);
        var hash=System.Security.Cryptography.SHA256.Create().ComputeHash(System.Text.Encoding.UTF8.GetBytes(version.ToString(Newtonsoft.Json.Formatting.None)));
        if(BitConverter.ToString(hash).Replace("-","").ToLowerInvariant()!=(string)row[4]){return "";}
        doc["title"]=pr["title"];
        doc["description"]=pr["description"];
        doc["draft"]=pr["isDraft"];
        doc["state"]=pr["status"];
        if(pr["reviewers"] is JArray){doc["reviewerCount"]=((JArray)pr["reviewers"]).Count;}
        doc["url"]="BASE/_git/refunds-api/pullrequest/1";
    }else{
        var f=record["fields"];
        if((string)f["System.TeamProject"]!="Checkout-Release" || (string)record["id"]!=(string)row[1] || (string)record["rev"]!=(string)row[4]){return "";}
        doc["title"]=f["System.Title"];
        doc["description"]=f["System.Description"];
        doc["state"]=f["System.State"];
        doc["criteria"]=f["Microsoft.VSTS.Common.AcceptanceCriteria"];
        doc["url"]="BASE/_workitems/edit/"+(string)row[1];
    }
    if(String.IsNullOrEmpty((string)doc["title"]) || String.IsNullOrEmpty((string)doc["description"])){return "";}
    return doc.ToString(Newtonsoft.Json.Formatting.None);
    }""".replace("SEQ", seq)
        .replace("SLOT", str(slot))
        .replace("BASE", f"https://dev.azure.com/{ORG}/{PROJECT}")
    )
    # Slot zero is always the work item. Eliminate the unreachable PR branch.
    if slot == 0:
        start = code.index('    if((string)row[0]=="fix"){')
        end = code.index("    }else{", start)
        code = (
            code[:start]
            + '    if((string)row[0]=="fix"){return "";}else{'
            + code[end + len("    }else{") :]
        )
    return var(seq, code)


def combined(reply):
    # Sort by term in the expression so the service can return the two rows in either order.
    routes = """@{
    var r=(IResponse)context.Variables["metadata"];
    if(r==null || r.StatusCode!=200){return "";}
    var data=r.Body.As<JObject>();
    if(data["error"]!=null){return "";}
    var rows=data["Tables"][0]["Rows"] as JArray;
    if(rows==null || rows.Count!=2 || !rows.All(x=>x is JArray && ((JArray)x).Count==8)){return "";}
    var dev=(bool)context.Variables["engineering"];
    var a=rows.FirstOrDefault(x=>(string)x[0]==(dev ? "bug" : "story"));
    var b=rows.FirstOrDefault(x=>(string)x[0]==(dev ? "fix" : "acceptance"));
    if(a==null || b==null || (string)a[1]!=(dev ? "2" : "1") || (string)b[1]!=(dev ? "PR1" : "3")){return "";}
    if((string)a[2]!="read_work_item" || (string)a[3]!="TracksRelease=Checkout 4.2"){return "";}
    if((string)b[2]!=(dev ? "read_pull_request" : "read_work_item")){return "";}
    if((string)b[3]!=(dev ? "TargetsRepository=refunds-api|FixesBug=2" : "TracksRelease=Checkout 4.2")){return "";}
    return new JArray(a,b).ToString(Newtonsoft.Json.Formatting.None);
    }"""
    out = var("routes", routes) + fail_if(
        'String.IsNullOrEmpty((string)context.Variables["routes"])',
        reply,
        "Fabric route",
    )
    for slot, key in enumerate(["first", "second"]):
        out += (
            fetch(slot)
            + project(slot)
            + fail_if(
                'String.IsNullOrEmpty((string)context.Variables["' + key + '"])',
                reply,
                "unverified " + key + " record",
            )
        )
    return out + reply("""
    var records=new JArray(JObject.Parse((string)context.Variables["first"]),JObject.Parse((string)context.Variables["second"]));
    var part=new JObject();
    part["type"]="text";
    part["text"]="Live Fabric Eventhouse route verified. Azure DevOps source data: "+records.ToString(Newtonsoft.Json.Formatting.None);
    var result=new JObject();
    result["content"]=new JArray(part);
    result["isError"]=false;
    obj["result"]=result;""")
