"""Isolated renewal playgrounds. Existing subscription and delegated pilot app only."""
import re, uuid, sys, json, time, subprocess, os
from .cloud import (ARM, AI, ACCOUNT, API, BASE, ROOT, PROJECT, ENDPOINT, TAG, Failure,
                    check, call, token)
from .identity import ALIASES, configure, graph, identities
from .connection import FIELDS, URL
from .delegated import STAGE, get, FOLDER, TENANT
from .renewal_notes import write
from concurrent.futures import ThreadPoolExecutor

NAMES=dict(zip(ALIASES,["nuvei-review-a","nuvei-review-b"]))
ENDPOINTS={a:ENDPOINT.rsplit("/",1)[0]+"/"+n for a,n in NAMES.items()}
SCOPES={a:BASE+"/projects/"+n for a,n in NAMES.items()}
AUTH="/providers/Microsoft.Authorization/"
RG=BASE.split("/providers/")[0]
V="?api-version=2022-04-01"
PREFIX="Microsoft.CognitiveServices/accounts/"
def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,ROOT+"/"+key))
READER="Nuvei isolated playground reader"
ROLES={
    READER:(uid(READER),[PREFIX+"projects/read"],[PREFIX+"AIServices/agents/read"]),
    "Foundry Agent Consumer":("eed3b665-ab3a-47b6-8f48-c9382fb1dad6",[],[PREFIX+"AIServices/endpoints/interact/action"])
}
def arm(path,body=None):
    return call(ARM,path,body,"PUT" if body is not None else "GET")
def ready(alias,create=False):
    scope=SCOPES[alias]
    name=NAMES[alias]
    tags=dict(TAG,scope=name)
    p=call(ARM,scope+API,optional=True)
    if p is None and create:
        check(not any(v["id"].lower()==scope.lower() for v in arm(BASE+"/projects"+API)["value"]),"Project exists")
        write(STAGE/(name+".creating"),{"time":time.time()})
        p=arm(scope+API,dict(location="swedencentral",tags=tags,identity=dict(type="SystemAssigned"),
                             properties=dict(displayName=name,description="Private synthetic renewal playground")))
    for _ in range(16):
        if p and p['properties'].get('provisioningState') in ("Succeeded","Failed"):break
        time.sleep(3)
        p=call(ARM,scope+API,optional=True)
    check(p and p["id"].lower()==scope.lower() and p["location"]=="swedencentral" and
          p["properties"]["provisioningState"]=="Succeeded" and all(p["tags"].get(k)==v for k,v in tags.items()),"Wrong project")
    print(alias,"isolated project ready",flush=True)
def owner_session():
    directory=FOLDER/"PilotRBAC"
    check(not directory.is_symlink() and not directory.stat().st_mode & 0o077,"Private CLI session required")
    env=dict(os.environ,AZURE_CONFIG_DIR=str(directory),AZURE_CORE_COLLECT_TELEMETRY="no")
    output=subprocess.run(["az","account","get-access-token","--subscription",ROOT.split("/")[-1],
                           "--resource",ARM+"/","-o","json"],env=env,text=True,capture_output=True)
    check(output.returncode==0,"Complete administrator sign-in first")
    info=json.loads(output.stdout)
    check(info["tenant"]==TENANT and info["subscription"]==ROOT.split("/")[-1],"Wrong administrator session")
    return {"Authorization":"Bearer "+info["accessToken"]}
def assign(scope,principal,role,create,headers=None):
    check(scope in SCOPES.values() and role.split("/")[-1] in [r[0] for r in ROLES.values()],"Out of scope")
    path=scope+AUTH+"roleAssignments/"+uid(scope+"/"+principal+"/"+role)+V
    obj=call(ARM,path,optional=True)
    if obj is None and create:
        for i in range(8):
            try:
                obj=call(ARM,path,dict(properties=dict(principalId=principal,principalType="User",roleDefinitionId=role)),"PUT",headers=headers)
                break
            except Failure as ex:
                if ex.code not in ("RoleDefinitionDoesNotExist","RoleDefinitionNotFound") or i==7:raise
                time.sleep(5)
    check(obj and obj["properties"]["scope"].lower()==scope.lower() and
          obj["properties"]["principalId"]==principal and obj["properties"]["roleDefinitionId"].lower()==role.lower(),"Wrong grant")
def roles(create=False):
    _,users=identities()
    for a in ALIASES:ready(a)
    headers=owner_session() if create else None
    for name,(rid,actions,data) in ROLES.items():
        ref=ROOT+AUTH+"roleDefinitions/"+rid
        r=call(ARM,ref+V,optional=True)
        if not r and create and name==READER:
            props=dict(roleName=name,description="Private Nuvei project and agent reads",type="CustomRole",
                       assignableScopes=[RG],permissions=[dict(actions=actions,notActions=[],dataActions=data,notDataActions=[])])
            r=call(ARM,ref+V,dict(properties=props),"PUT",headers=headers)
        check(r,"Missing role")
        props=r["properties"]
        if name==READER:check(props["assignableScopes"]==[RG],"Wrong role scope")
        check(props["roleName"]==name and props["permissions"]==[dict(actions=actions,notActions=[],dataActions=data,notDataActions=[])],"Wrong role")
        for a,user in zip(ALIASES,users):
            assign(SCOPES[a],user,ref,create and name!="Foundry Agent Consumer",headers)
            print(a,name,"checked at private project only")
def verify_access(a):
    for host,path,allowed in [(ARM,v+API,k==a) for k,v in SCOPES.items()]+[
        (e,"/agents?api-version=v1",k==a) for k,e in ENDPOINTS.items()]+[(ENDPOINT,"/agents?api-version=v1",False)]:
        t=get(a,ARM+"/" if host==ARM else AI)
        try:
            r=call(host,path,headers={"Authorization":"Bearer "+t})
            check(allowed,"Unexpected project read")
            print(a,"own project" if host==ARM else "own agents",200)
        except Failure as e:
            print(a,"own" if allowed else "other/shared",e.status,e.code)
            check(not allowed and e.status==403,"Unverified project isolation")

if __name__=="__main__":
    cmd,=sys.argv[1:]
    try:
        if cmd in ("projects","access"):
            token(ARM+"/")
            with ThreadPoolExecutor(2) as p:
                list(p.map((lambda a:ready(a,True)) if cmd=="projects" else verify_access,ALIASES))
        elif cmd in ("roles","check"): roles(cmd=="roles")
        else:raise ValueError("Unknown operation")
    except Failure as e:
        print(e,re.sub(r"[a-zA-Z0-9_!.-]{24,}","[id]",e.message[:250]))
        sys.exit(1)
