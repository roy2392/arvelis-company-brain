"""Validate local Foundry run receipts and export a comparison without private references or session IDs."""
from .delegated import ALIASES, ASSISTANT, CAP, QUESTION, HERE, trial, approved_request, check, json
from datetime import datetime, timezone

def utc(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc).isoformat()

def comparison():
    seen=set()
    report={"agent":ASSISTANT,"version":"2","question":QUESTION,"scope":CAP,"users":{}}
    prompts={}
    for user,own,other in zip(ALIASES,"AB","BA"):
        access=json.loads((HERE/f"sharepoint-{user}.json").read_text())
        checks=access["delegatedGraphItemStatus"]
        check(access["identity"]==user and checks["Renewal-Review.txt"]==200,"Shared note unavailable")
        for ext in ("docx","txt"):
            check(checks[f"Renewal-Account-{own}.{ext}"]==200 and checks[f"Renewal-Account-{other}.{ext}"] in (403,404),"File visibility mismatch")
        rows=[]
        report["users"][user]={"graphCheckedAt":utc(access["checkedAt"]),"directGraph":checks,"workIQ":rows}
        for run,term in [("indexed","renewal review"),("keyword","renewal")]:
            folder=trial(user,run)
            def load(name):
                return json.loads((folder/(name+".json")).read_text())
            initial=load("pending")
            check(initial["question"].startswith(QUESTION) and initial["question"]==prompts.setdefault(run,initial["question"]),"Mismatch in prompts")
            cid=initial["cid"]
            check(cid not in seen,"Shared conversation")
            seen.add(cid)
            auth=load("authorized") if (folder/"authorized.json").exists() else initial
            result=load("result")
            for rec in [initial,auth,result]:
                r=rec["response"]
                check(rec["cid"]==r["conversation"]["id"]==cid and r["status"]=="completed","Wrong conversation")
                check(r["agent_reference"]["name"]==ASSISTANT and str(r["agent_reference"]["version"])=="2","Unexpected version")
            request,=[x for x in auth["response"]["output"] if x["type"]=="mcp_approval_request"]
            out=result["response"]["output"]
            call,=[x for x in out if x["type"]=="mcp_call"]
            check(approved_request(request)==call["approval_request_id"] and call["status"]=="completed","Unverified approval")
            check(call["name"]==request["name"] and call["server_label"]==request["server_label"] and
                  json.loads(call["arguments"])==json.loads(request["arguments"]) and json.loads(call["arguments"])["query"]==term,"Scope drift")
            data=json.loads(call["output"])["application/vnd.ms-workiq.retrieval"]
            check(data["stoppedReason"]=="completed" and len(data["results"])==data["resultCount"],"Incomplete result")
            messages=[x for x in out if x["type"]=="message"]
            check(messages,"No answer")
            body=json.dumps(out).lower()
            foreign=(HERE.parent/".venv"/f"caldova-Account-{other}.ref").read_text().strip().lower()
            check(all(s not in body for s in (foreign,"beacon systems" if other=="B" else "pravora financial","renewal-account-"+other.lower())),"Unexpected cross-portfolio evidence")
            rows.append({"query":term,"completedAt":utc(r.get("completed_at") or r["created_at"]),"status":data["stoppedReason"],"results":data["resultCount"],
                         "fileCitationCount":sum(len(c.get("annotations",[])) for m in messages for c in m["content"]),"privateReferenceReturned":(HERE.parent/".venv"/f"caldova-Account-{own}.ref").read_text().strip().lower() in body})
    report["distinctConversations"]=len(seen)
    return report

if __name__=="__main__":
    data=comparison()
    (HERE/"workiq-comparison.json").write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps(data,indent=2))
