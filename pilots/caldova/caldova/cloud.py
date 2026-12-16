"""Caldova-only pilot provisioning. No global Azure context change or saved credentials."""
import base64, functools, json, subprocess, sys, time, urllib.request as http, urllib.error
from pathlib import Path

TENANT = "f6c8ab4c-adc0-43e6-9b9c-1c8f7306d446"
SUB = "39bb8b03-c43d-4e7b-8ef0-28b957618c7e"
DOMAIN = "caldova42017720.onmicrosoft.com"
ARM = "https://management.azure.com"
FAB = "https://api.fabric.microsoft.com"
GRAPH = "https://graph.microsoft.com"
AI = "https://ai.azure.com"
ROOT = "/subscriptions/" + SUB
ACCOUNT = "zalta-project-caldova42-resource"
BASE = ROOT + "/resourceGroups/NetworkWatcherRG/providers/Microsoft.CognitiveServices/accounts/" + ACCOUNT
NAME = "nuvei-caldova-pilot"
PROJECT = BASE + "/projects/" + NAME
ENDPOINT = "https://" + ACCOUNT + ".services.ai.azure.com/api/projects/" + NAME
API = "?api-version=2025-06-01"
TAG = {"workload": "nuvei-caldova", "purpose": "synthetic-pilot"}
HERE = Path(__file__).resolve().parent

class Failure(RuntimeError):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message
        super().__init__(f"HTTP {status} {code}")

class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self,*args): return None

def check(cond, reason):
    if not cond: raise ValueError(reason)

@functools.lru_cache(None)
def token(resource):
    t = subprocess.run(["az","account","get-access-token","--subscription",SUB,"--resource",resource,
                        "--query","accessToken","-o","tsv"],capture_output=True,text=True,check=True).stdout.strip()
    c = json.loads(base64.urlsafe_b64decode(t.split('.')[1]+'==='))
    check(c["tid"]==TENANT and c.get("upn",c.get("unique_name","")).lower() in
          ("charlottew@"+DOMAIN, "admin@"+DOMAIN), "Unexpected operator or tenant")
    return t

def call(host,path,body=None,method=None,*,optional=False,headers=None):
    projects={ENDPOINT.rsplit("/",1)[0]+"/nuvei-review-"+k for k in "ab"}|{ENDPOINT}
    audience = AI if host in projects else {ARM:ARM+"/",FAB:FAB,GRAPH:GRAPH+"/"}[host]
    check(path.startswith('/') and '..' not in path,"Invalid API path")
    if host==ARM: check(path.lower().startswith(ROOT.lower()+'/'),"Outside subscription")
    h = {"Authorization":"Bearer "+token(audience),"Content-Type":"application/json"}
    if host==FAB: h["x-ms-fabric-skill"]="fabriciq-ontology-cli"
    if host in projects: h["Foundry-Features"]="MicrosoftCopilot=V1Preview,Skills=V1Preview"
    h.update(headers or {})
    req=http.Request(host+path, None if body is None else json.dumps(body).encode(),h,method=method)
    try:
        with http.build_opener(NoRedirect).open(req,timeout=110) as resp:
            raw=resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        if e.code==404 and optional: return None
        try:
            payload=json.load(e)
            err=payload.get("error",{"code":payload.get("errorCode","unknown"),"message":payload.get("message","")})
        except ValueError: err={}
        if not isinstance(err,dict): err={}
        raise Failure(e.code,err.get("code","unknown"),err.get("message","")) from None

def project(create=False):
    a=call(ARM,BASE+API)
    check(a["location"]=="swedencentral" and a["properties"]["allowProjectManagement"],"Unexpected Foundry parent")
    p=call(ARM,PROJECT+API,optional=True)
    if p is None and create:
        call(ARM,PROJECT+API,{"location":"swedencentral","tags":TAG,"identity":{"type":"SystemAssigned"},
          "properties":{"displayName":NAME,"description":"Nuvei synthetic renewal and Work IQ pilot"}},"PUT")
        for _ in range(40):
            p=call(ARM,PROJECT+API,optional=True)
            if p and p["properties"]["provisioningState"] in ("Succeeded","Failed"): break
            time.sleep(4)
    check(p and p["id"].lower()==PROJECT.lower() and p.get("tags",{}).get("workload")==TAG["workload"],"Unverified pilot project")
    check(p["properties"]["provisioningState"]=="Succeeded","Project not ready")
    print("Foundry project verified",p["name"],p["location"])
    return p

def foundry(path,body=None,optional=False):
    return call(ENDPOINT,path+"?api-version=v1",body,optional=optional)

if __name__=="__main__":
    if sys.argv[1:]==["create-project"]: project(True)
    elif sys.argv[1:]==["check-project"]: project()
    else: raise SystemExit("Use create-project or check-project")
