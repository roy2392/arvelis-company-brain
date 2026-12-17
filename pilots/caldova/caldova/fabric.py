"""Caldova Fabric resources. Restricted to one tenant, workspace and capacity."""
from .cloud import *
import re,hashlib,uuid
from concurrent.futures import ThreadPoolExecutor
WS="3ec20a36-4a54-4c7a-b7f8-b9faf023d49f"
W="/v1/workspaces/"+WS

CAPID="2fa5e3d7-055e-401a-8560-d902c07afeb8"
STAGE=HERE.parent/".venv"/"caldova-fabric"
LAKE="NuveiBrainPilotData"
EH="NuveiBrainPilotEventhouse"
DB="NuveiBrainPilot"
ONTO="NuveiBrainPilotOntology"
AGENT="NuveiRenewalAgent"
def workspace():
    rows=call(FAB,"/v1/workspaces")["value"]
    check([x["id"] for x in rows if x["displayName"]=="Nuvei Caldova Pilot"]==[WS],"Workspace mismatch")
    w=call(FAB,W)
    check(w.get("capacityId")==CAPID and w["capacityAssignmentProgress"]=="Completed","Wrong Fabric capacity")
    return w
def fab(path,body=None,method=None,skill="fabriciq-ontology-cli",result=True):
    check(path.startswith(W+"/") and ".." not in path,"Wrong path")
    headers={"Content-Type":"application/json","Authorization":"Bearer "+token(FAB),"x-ms-fabric-skill":skill}
    req=http.Request(FAB+path,None if body is None else json.dumps(body).encode(),headers,method=method)
    try:
        with http.build_opener(NoRedirect).open(req,timeout=150) as resp:
            if resp.status!=202:return json.loads(resp.read() or "{}")
            op=resp.headers.get("x-ms-operation-id") or resp.headers.get("Location","").split("/")[-1]
            delay=int(resp.headers.get("Retry-After","5"))
    except urllib.error.HTTPError as e:
        print("Fabric",path.split("/")[-1],e.code,e.read().decode()[:360])
        raise
    path="/v1/operations/"+str(uuid.UUID(op))
    print("Submitted",op,flush=True)
    for n in range(70):
        time.sleep(delay if n==0 else 5)
        state=call(FAB,path,headers={"x-ms-fabric-skill":skill})
        if state["status"]=="Succeeded":
            if result:return call(FAB,path+"/result",headers={"x-ms-fabric-skill":skill})
            return state
        if state["status"] in ("Failed","Cancelled","Canceled"):
            raise ValueError(str(state.get("error",{}))[:500])
    raise TimeoutError(op)
def find(kind,name,required=True):
    skill="eventhouse-cli" if kind in ("Eventhouse","KQLDatabase") else "fabriciq-ontology-cli"
    r=fab(W+"/items?type="+kind,skill=skill)
    rows=[x for x in r["value"] if x["displayName"]==name and x["type"]==kind]
    check(len(rows)<=1 and not r.get('continuationToken'),"Incomplete inventory")
    if not rows and not required: return None
    check(rows and rows[0]["workspaceId"]==WS,"Item missing "+name)
    return str(uuid.UUID(rows[0]["id"]))
def create(kind,name,path,**kwargs):
    skill="eventhouse-cli" if kind in ("Eventhouse","KQLDatabase") else "fabriciq-ontology-cli"
    item=find(kind,name,False)
    if not item:
        body={"displayName":name,"description":"Caldova synthetic Nuvei renewal pilot. Restricted test data.",**kwargs}
        fab(W+"/"+path,body,skill=skill,result=False)
        for _ in range(10):
            item=find(kind,name,False)
            if item:break
            time.sleep(4)
    check(item,"Unverified "+kind)
    print(kind,name,item,flush=True)
    return item
def store():
    workspace()
    def lake():return create("Lakehouse",LAKE,"lakehouses",creationPayload={"enableSchemas":True})
    def event():
        eh=create("Eventhouse",EH,"eventhouses")
        return create("KQLDatabase",DB,"kqlDatabases",creationPayload={"databaseType":"ReadWrite","parentEventhouseItemId":eh})
    def agent():return create("DataAgent",AGENT,"dataAgents")
    with ThreadPoolExecutor(3) as pool:
        tasks=[pool.submit(fn) for fn in (lake,event,agent)]
        for t in tasks:t.result()
if __name__=="__main__" and sys.argv[1:]==["create"]:store()

def principal_manifest():
    legacy = STAGE / "manifest.json"
    path = legacy if legacy.exists() else STAGE.parent / "checkout-principals.json"
    return json.loads(path.read_text())
