"""Caldova renewal notes. Gate every request on current caller access to pinned items."""
from concurrent.futures import ThreadPoolExecutor
import json, os, re, sys, time
from .delegated import (ALIASES, ASSISTANT, SITE, FOLDER, STAGE, QUESTION, AI, GRAPH, ENDPOINT,
                        TENANT, check, call, get, profile, validate_agent, Failure)

def resolve(alias,ext):
    check(alias in ALIASES and ext in ("docx","txt"),"Unsupported caller or file type")
    token=get(alias,GRAPH+"/")
    registry=json.loads((STAGE/"review-items.json").read_text())
    drive=registry['drive']
    check(re.fullmatch(r'[a-zA-Z0-9!_-]+',drive),"Invalid drive ID")
    def probe(name):
        entry=registry["items"][name]
        check(re.fullmatch('[A-Za-z0-9]{34}',entry['id']),"Invalid pinned item")
        root="/drives/"+drive+"/items/"+entry["id"]
        try:
            obj=call(GRAPH,"/v1.0"+root+"?$select=id,name,parentReference,sharepointIds,webUrl,eTag,size,file",
                     headers={"Authorization":"Bearer "+token})
        except Failure as ex:
            if ex.status in (403,404):return None
            raise
        ids=obj["sharepointIds"]
        check(obj["id"]==entry["id"] and obj["name"]==name and obj["webUrl"].startswith(SITE+"/") and
              ids["siteUrl"].rstrip("/")==SITE and ids["tenantId"]==TENANT and
              obj["parentReference"]["driveId"]==drive and ids["listItemUniqueId"]==entry["uid"] and
              obj["eTag"]==entry["eTag"] and obj["size"]==entry["size"] and
              obj["file"]["hashes"]["quickXorHash"]==entry["hash"],"Changed note")
        if ext=="txt":
            check(obj["webUrl"].replace(" ","%20")==SITE+"/Shared%20Documents/"+name and
                  obj["file"]["mimeType"]=="text/plain" and 0<obj["size"]<=1024,"Unexpected citation or format")
        return {"name":name,"url":SITE+"/Shared%20Documents/"+name,"webUrl":obj["webUrl"],
                "path":root+"/content","uid":entry["uid"],"size":entry["size"],"hash":entry["hash"]}
    names=["Renewal-Account-"+k+"."+ext for k in "AB"]
    with ThreadPoolExecutor(2) as pool:
        visible=list(filter(None,pool.map(probe,names)))
    check(len(visible)==1,"No unique source-authorized note")
    return visible[0]

def scope(note):
    return [{"name":"OneDriveAndSharePoint","items_by_url":[{"url":note["url"]}]}]

def authorize(item,note):
    check(item.get("type")=="mcp_approval_request" and (item.get("server_label"),item.get("name")) in
          {("workiq","retrieve"),("managed_tools","workiq___retrieve")},"Unexpected tool")
    a=json.loads(item["arguments"])
    check(a.pop("includeDeveloperCard",False) is False and a.pop("strategy","grounding")=="grounding" and
          a=={"query":"renewal review","capabilities":scope(note)},"Unexpected search or scope")
    return item["id"]

def write(path,obj):
    with path.open("x") as f:
        os.chmod(path,0o600)
        json.dump(obj,f)

def run(alias,tag="exact"):
    profile(alias)
    validate_agent()
    note=resolve(alias,"docx")
    t=get(alias,AI)
    endpoint="/agents/"+ASSISTANT+"/endpoint/protocols/openai/"
    def post(s,body):
        return call(ENDPOINT,endpoint+s+'?api-version=v1',body,headers={"Authorization":"Bearer "+t})
    check(tag=="exact","Unexpected test")
    folder=FOLDER/alias/tag
    folder.mkdir(mode=0o700,exist_ok=False)
    cid=post("conversations",{})["id"]
    directive="For the single authorized pilot SharePoint retrieval, narrow items_by_url to the following document inside the site. Use this exact capabilities array and the exact query 'renewal review'. "+json.dumps(scope(note))
    write(folder/"request.json",dict(cid=cid,question=QUESTION,source=note["name"]))
    r=post("responses",{"conversation":cid,"input":QUESTION+"\n"+directive})
    write(folder/"pending.json",r)
    check(r["conversation"]["id"]==cid and r["agent_reference"]["name"]==ASSISTANT and
          str(r["agent_reference"]["version"])=="2" and r["status"]=="completed","Wrong origin")
    actions=[x for x in r["output"] if x["type"] not in ("message","reasoning","function_call","function_call_output")]
    print(alias,[x['type'] for x in r['output']],flush=True)
    for x in r["output"]:
        if x["type"]=="function_call":
            check(x["name"]=="skill" and json.loads(x["arguments"])=={"skill":"nuvei-review-notes"},"Unexpected skill")
    check(len(actions)==1,"Expected one request")
    approval=authorize(actions[0],note)
    check(note==resolve(alias,"docx"),"Access changed")
    result=post("responses",{"conversation":cid,"input":[{"type":"mcp_approval_response","approval_request_id":approval,"approve":True}]})
    write(folder/"result.json",result)
    print(alias,result["status"],[x['type'] for x in result['output']])

if __name__=="__main__":
    run(sys.argv[1])
