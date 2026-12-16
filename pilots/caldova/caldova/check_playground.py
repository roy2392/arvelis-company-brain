"""Offline audit of native endpoint transcripts. No prompt augmentation or answer generation."""
from .play_agent import AGENT, NAMES, ALIASES, SITE, paths, check, json
from .play_notes import items
from .delegated import FOLDER, QUESTION
from .cloud import HERE
from .note_reader import fields
from datetime import datetime, timezone
import re, sys

def report(version, aliases=ALIASES):
    check(version in ("2","4","5"),"Unaudited version")
    check(aliases and set(aliases)<=set(ALIASES),"Unknown caller")
    summary=dict(agent=AGENT,version=version,question=QUESTION,evidence="Foundry agent endpoint",playgroundUIVerified=False,users={})
    seen=set()
    for a,k,foreign in zip(ALIASES,"AB","BA"):
        if a not in aliases:continue
        folder=FOLDER/a/("native-v"+version)
        def load(n):
            return json.loads((folder/(n+".json")).read_text())
        req=load("request")
        check(req["question"]==QUESTION and req["cid"] not in seen,"Wrong question or conversation")
        seen.add(req["cid"])
        pending=load("pending")
        result=load("result")
        for response in (pending,result):
            check(response["conversation"]["id"]==req["cid"] and response["status"]=="completed" and
                  response["agent_reference"]["name"]==AGENT and str(response["agent_reference"]["version"])==version,
                  "Wrong agent result")
        approval,=[i for i in pending["output"] if i["type"]=="mcp_approval_request"]
        tool,=[i for i in result["output"] if i["type"]=="mcp_call"]
        check(tool["approval_request_id"]==approval["id"],"Wrong approval")
        allowed=paths() if version!="2" else [root+"?$select=name,description,webUrl" for root,_ in items()]
        for x in (approval,tool):
            args=json.loads(x["arguments"])
            check(x["name"]=="workiq___fetch" and x["server_label"]=="managed_tools" and
                  args.pop("includeDeveloperCard",False) is False and args==dict(entityUrls=allowed),"Unexpected call")
        if version=="2":
            rows=json.JSONDecoder().raw_decode(tool["error"]["message"].split(": ",1)[1])[0]["results"]
            check(sorted(r["statusCode"] for r in rows)==[200,404],"Unexpected batch statuses")
            documents=[r["data"] for r in rows if r["statusCode"]==200]
        else:
            check(tool["status"]=="completed" and not tool.get("error"),"Failed Work IQ call")
            rows=json.loads(tool["output"])["results"]
            check([r["statusCode"] for r in rows]==[200],"Unexpected status")
            documents=rows[0]["data"]["value"]
        document,=[i for i in documents if i.get("description") and i["name"].endswith(".docx")]
        name=f"Renewal-Account-{k}.docx"
        check(document["name"]==name and document["webUrl"].startswith(SITE+"/"),"Wrong user source")
        customer,reason,ref=fields(document["description"].encode())
        source=SITE+"/Shared%20Documents/"+name
        original=(HERE.parent/".venv"/f"caldova-Account-{k}.ref").read_text().strip()
        other=(HERE.parent/".venv"/f"caldova-Account-{foreign}.ref").read_text().strip()
        body="\n".join(c["text"] for m in result["output"] if m["type"]=="message" for c in m["content"] if c.get("text"))
        check(original==ref and all(s in body for s in [customer,reason,ref]) and
              re.findall(r"\]\((https?://[^)]+)\)",body)==[source],"Unverified answer or citation")
        if version=="5":
            check(not any(i["type"]=="message" for i in pending["output"]),"Unexpected preamble")
            lines=[line.strip() for line in body.splitlines() if line.strip()]
            check(lines==[customer,reason,ref,f"[Renewal review]({source})"],
                  "Unexpected fields, duplicate reference or incorrect link")
        all_text=json.dumps([pending["output"],result["output"]]).lower()
        check(all(s.lower() not in all_text for s in (other,f"Renewal-Account-{foreign}.",
              "Beacon Systems" if k=="A" else "Pravora Financial")),"Foreign evidence")
        summary["users"][a]=dict(project=NAMES[a],customer=customer,reason=reason,referenceMatched=True,
            citation=source,foreignContent=False,toolStatus=tool["status"],workIQStatus=[r["statusCode"] for r in rows],
            completedUtc=datetime.fromtimestamp(result["completed_at"],timezone.utc).isoformat())
    return summary

if __name__=="__main__":
    v,=sys.argv[1:]
    data=report(v)
    with (HERE/f"playground-v{v}.json").open("x") as f:
        f.write(json.dumps(data,indent=2)+"\n")
    print("Verified both native answers, references and citations on version",v)
