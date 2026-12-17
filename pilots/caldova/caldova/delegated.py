"""Two isolated operator-assisted pilot logins. Never fall back to administrator tokens."""
import os,re
from .fabric import *
from .identity import ALIASES,site
from .agent import AGENT as ASSISTANT
from .connection import TARGET
FOLDER=Path.home()/".azure"/"nuvei-caldova-sessions"
SITE="https://caldova42017720.sharepoint.com/sites/NuveiCaldovaReview"
QUESTION="From the pilot renewal review notes I can access, which customer needs follow-up, what is the reason, and what is the review reference? Cite each source."
CAP=[{"name":"OneDriveAndSharePoint","items_by_url":[{"url":SITE}]}]
def approved_request(x):
    check(x.get("type")=="mcp_approval_request" and (x.get("server_label"),x.get("name")) in
          {("workiq","retrieve"),("managed_tools","workiq___retrieve")},"Wrong tool")
    a=json.loads(x["arguments"])
    check(a.pop("includeDeveloperCard",False) is False,"Unexpected developer card")
    check(set(a)<= {"query","strategy","capabilities"} and a.get("strategy","grounding")=="grounding" and
          a.get("capabilities")==CAP and isinstance(a.get("query"),str) and 0<len(a["query"])<500 and
          "renewal" in a["query"].lower() and not re.search(r'https?:|@|[\\/]',a["query"]),"Outside review scope")
    return x["id"]
def claims(t,alias):
    m=principal_manifest()
    check(alias in ALIASES and m["tenant"]==TENANT,"Wrong pilot")
    c=json.loads(base64.urlsafe_b64decode(t.split('.')[1]+'==='))
    check(c["tid"]==TENANT and c['oid']==m["principals"]["AB"[ALIASES.index(alias)]] and
          c.get('preferred_username',c.get('upn',c.get('unique_name',''))).lower()==alias.lower()+"@"+DOMAIN and
          int(c['exp'])>time.time()+120,"Unexpected signed-in user")
def profile(alias):
    check(alias in ALIASES,"Use a pilot user")
    p=FOLDER/alias
    for path in [FOLDER,p]:
        path.mkdir(mode=0o700,exist_ok=True)
        check(not path.is_symlink() and path.stat().st_uid==os.getuid() and not path.stat().st_mode & 0o077,"Config directory permissions")
    return dict(os.environ,AZURE_CONFIG_DIR=str(p),AZURE_CORE_LOGIN_EXPERIENCE_V2="off",AZURE_CORE_COLLECT_TELEMETRY="no")
def get(alias,res):
    a=subprocess.run(["az","account","get-access-token","--tenant",TENANT,"--resource",res,"--query","accessToken","-o","tsv"],env=profile(alias),text=True,capture_output=True)
    check(a.returncode==0,"Delegated login needed for "+res)
    t=a.stdout.strip()
    claims(t,alias)
    return t
def login(alias):
    env=profile(alias)
    prior=subprocess.run(["az","account","list","--all","-o","json"],env=env,capture_output=True,text=True,check=True)
    check(json.loads(prior.stdout)==[] and not (FOLDER/alias/"pending.json").exists(),"Check existing delegated session first")
    subprocess.run(["az","login","--tenant",TENANT,"--use-device-code","--allow-no-subscriptions","--output","none"],env=env,check=True)
    get(alias,AI)
    print("Verified delegated Foundry identity",alias)
def direct(alias,word=False):
    t=get(alias,GRAPH+"/")
    h={"Authorization":"Bearer "+t}
    # Locate the private drive via the provisioner. File probes use only the seller.
    drive=site()
    check(drive["webUrl"].startswith(SITE+"/"),"Unexpected site")
    checks={}
    for name in (["Account-A","Account-B"] if word else ["Review","Account-A","Account-B"]):
        filename="Renewal-"+name+(".docx" if word else ".txt")
        want=name=="Review" or name=="Account-"+"AB"[ALIASES.index(alias)]
        root="/v1.0/drives/"+drive["id"]
        ref=call(GRAPH,root+"/root:/"+filename+"?$select=id")
        try:
            obj=call(GRAPH,root+"/items/"+ref["id"]+"?$select=id,name,webUrl",headers=h)
            ok=obj["name"]==filename and obj["webUrl"].startswith(SITE+"/")
            check(ok and want,"Unexpected direct access")
            checks[filename]=200
        except Failure as err:
            check(not want and err.status in (403,404),"Unexpected Graph denial")
            checks[filename]=err.status
        print(alias,filename,checks[filename])
    return checks
def validate_agent():
    for i in range(3):
        try:
            a=foundry("/agents/"+ASSISTANT)
            break
        except Failure as e:
            if e.status!=404 or i==2:raise
            time.sleep(2+i)
    check(a["name"]==ASSISTANT,"Unexpected agent")
    d=a["versions"]["latest"]
    tools=[t for t in d['definition']['tools'] if t['type']=='mcp']
    check(str(d["version"])=="2" and len(tools)==1 and tools[0]['server_url']==TARGET and
          tools[0]['project_connection_id'].lower()==(PROJECT+'/connections/nuvei-workiq').lower() and
          tools[0]['require_approval']=="always" and tools[0]['allowed_tools']['tool_names']==['retrieve'],"Agent changed")
def trial(alias,run):
    check(alias in ALIASES and run in ("","word","indexed","keyword"),"Unknown trial")
    profile(alias)
    directory=FOLDER/alias/run
    directory.mkdir(mode=0o700,exist_ok=True)
    check(not directory.is_symlink(),"Unexpected session directory")
    return directory
def begin(alias,run=""):
    validate_agent()
    t=get(alias,AI)
    dest=trial(alias,run)/"pending.json"
    check(not dest.exists(),"Conversation already started")
    def post(s,b):
        return call(ENDPOINT,"/agents/"+ASSISTANT+"/endpoint/protocols/openai/"+s+"?api-version=v1",b,headers={"Authorization":"Bearer "+t})
    cid=post("conversations",{})['id']
    prompt=QUESTION if not run else QUESTION+" Use one Work IQ retrieve call scoped to the pilot SharePoint site with search query 'renewal review'."
    if run=="keyword":prompt=prompt.replace("'renewal review'","'renewal'")
    r=post("responses",{"conversation":cid,"input":prompt})
    types=[x['type'] for x in r['output']]
    print(alias,types)
    if 'oauth_consent_request' in types:
        o=next(x for x in r['output'] if x['type']=='oauth_consent_request')
        print("Consent required",sorted(o.keys()))
    elif 'mcp_approval_request' in types:
        check(len([x for x in types if x=='mcp_approval_request'])==1,"Multiple requests")
        approved_request(next(x for x in r['output'] if x['type']=='mcp_approval_request'))
        print("Validated a single pilot-site request. No retrieval submitted.")
    else:raise ValueError("No approved tool")
    with dest.open("x") as out:
        os.chmod(dest,0o600)
        json.dump({"cid":cid,"response":r,"question":prompt},out)
def advance(alias,run=""):
    validate_agent()
    t=get(alias,AI)
    directory=trial(alias,run)
    files=[directory/n for n in ("pending.json","authorized.json","result.json")]
    current=max(i for i,p in enumerate(files) if p.exists())
    check(current<2,"Already completed")
    doc=json.loads(files[current].read_text())
    cid=doc["cid"]
    r=doc["response"]
    check(r["conversation"]["id"]==cid and r["status"]=="completed","Conversation mismatch")
    check(all(x.get("response_id")==r["id"] and x.get("agent_reference",{}).get("name")==ASSISTANT and
              str(x["agent_reference"].get("version"))=="2" for x in r["output"] if x["type"]!="reasoning"),"Unexpected response origin")
    items=[x for x in r["output"] if x["type"] not in ("reasoning","message")]
    if [x["type"] for x in items]==["function_call","function_call_output","mcp_approval_request"]:
        fn,done,_=items
        check(fn["name"]=="skill" and json.loads(fn["arguments"])=={"skill":"nuvei-review-notes"} and
              fn["status"]==done["status"]=="completed" and fn["call_id"]==done["call_id"] and
              done["output"]=='Skill "nuvei-review-notes" loaded successfully. Follow the instructions in the skill context.',
              "Unexpected pre-retrieval action")
        items=items[2:]
    check(len(items)==1,"Manual review required")
    x=items[0]
    if x["type"]=="oauth_consent_request":
        check(current==0 and x["server_label"]=="workiq" and x["agent_reference"]["name"]==ASSISTANT,"Unexpected consent")
        content=doc.get("question",QUESTION)
        dest=files[1]
    else:
        approval=approved_request(x)
        content=[{"type":"mcp_approval_response","approval_request_id":approval,"approve":True}]
        dest=files[2]
    marker=dest.with_suffix(".started")
    with marker.open("x") as f:f.write(str(time.time()))
    data=call(ENDPOINT,"/agents/"+ASSISTANT+"/endpoint/protocols/openai/responses?api-version=v1",
              {"conversation":cid,"input":content},headers={"Authorization":"Bearer "+t})
    with dest.open("x") as f:
        os.chmod(dest,0o600)
        json.dump({"cid":cid,"response":data},f)
    print(alias,data.get("status"),[x["type"] for x in data["output"]])
    for item in data["output"]:
        if item["type"]=="mcp_approval_request":
            approved_request(item)
            print("Only the private review site is requested")
if __name__=="__main__":
    alias=sys.argv[2]
    check(alias in ALIASES,"Pilot user required")
    if sys.argv[1]=="begin":check(not (FOLDER/alias/"pending.json").exists(),"Request already in progress")
    {"login":login,"direct":direct,"begin":begin,"advance":advance,"who":lambda a: (get(a,AI) and print("Verified",a))}[sys.argv[1]](alias)
