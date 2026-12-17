"""Operator audit of the two synthetic pilot runs, without exporting private reference values."""
from datetime import datetime, timezone
from urllib.error import HTTPError
import json
import re
import sys
from .cloud import HERE, GRAPH, NoRedirect, http, check
from .note_reader import (READER, ALIASES, QUESTION, STAGE, directory, fields, get,
                          receipt, resolve, verify)


def probe(alias, note, raw):
    registry=json.loads((STAGE/"review-items.json").read_text())
    check(set(registry["items"])=={f"Renewal-Account-{k}.{ext}" for k in "AB" for ext in ("txt","docx")},
          "Unexpected source registry")
    token=get(alias,GRAPH+"/")
    result={}
    for name,item in registry["items"].items():
        if not name.endswith(".txt"):continue
        check(re.fullmatch("[A-Za-z0-9]{34}",item["id"]),"Bad item ID")
        path="/drives/"+registry["drive"]+"/items/"+item["id"]+"/content"
        check(re.fullmatch(r"/drives/[a-zA-Z0-9!_-]+/items/[a-zA-Z0-9]{34}/content",path),"Bad item path")
        own=name==note["name"]
        check(own==(path==note["path"]),"Note moved")
        req=http.Request(GRAPH+"/beta"+path+"Stream",headers={"Authorization":"Bearer "+token})
        try:
            with http.build_opener(NoRedirect).open(req,timeout=30) as response:
                check(own and response.status==200,"Unexpected access")
                check(response.read(1025)==raw,"Graph and Work IQ differ")
                result["own"]=response.status
        except HTTPError as err:
            check(not own and err.code in (403,404),"Unexpected Graph result")
            result["other"]=err.code
    check(set(result)=={"own","other"},"Incomplete evidence")
    return result


def audit(tag):
    verify()
    report=dict(agent=READER,version="1",question=QUESTION,tool="workiq.fetch_blob",
                routing="Current delegated Graph visibility of two pinned text notes",
                answer="Client formats verified bytes returned by Work IQ",users={})
    seen=set()
    # The expected assignments below are acceptance criteria only. The reader never uses them.
    for alias,k,other in zip(ALIASES,"AB","BA"):
        folder=directory(alias,tag)
        note=resolve(alias,"txt")
        check(note["name"]==f"Renewal-Account-{k}.txt","Unexpected pilot assignment")
        cid,stamp,raw=receipt(folder,note)
        check(cid not in seen,"Reused conversation")
        seen.add(cid)
        customer,reason,ref=fields(raw)
        expected=(HERE.parent/".venv"/f"caldova-Account-{k}.ref").read_text().strip()
        foreign=(HERE.parent/".venv"/f"caldova-Account-{other}.ref").read_text().strip()
        answer=(folder/"answer.md").read_text()
        check(ref==expected and all(answer.count(v)==1 for v in (QUESTION,customer,reason,ref,note["url"])),
              "Answer differs from authorized source")
        text=(answer+raw.decode()+(folder/"result.json").read_text()).casefold()
        check(all(v.casefold() not in text for v in (foreign,f"Renewal-Account-{other}",
              "Beacon Systems" if k=="A" else "Pravora Financial")),"Other portfolio present")
        status=probe(alias,note,raw)
        report["users"][alias]=dict(completedUtc=datetime.fromtimestamp(stamp,timezone.utc).isoformat(),
            workIQStatus=200,verifiedBytes=len(raw),customer=customer,reason=reason,
            citation=note["url"],referenceMatched=True,otherPortfolioInAnswer=False,
            graphContentStream=status,byteForByteMatch=True)
    report["distinctConversations"]=len(seen)
    report["graphRecheckedUtc"]=datetime.now(timezone.utc).isoformat()
    return report


if __name__=="__main__":
    tag,=sys.argv[1:]
    report=audit(tag)
    destination=HERE/("workiq-resolution.json" if tag=="blob" else f"workiq-{tag}.json")
    with destination.open("x") as out:
        out.write(json.dumps(report,indent=2)+"\n")
    print("Two verified answers",destination)
