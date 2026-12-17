"""Add only the two private Foundry callbacks to the existing pilot app."""
from .playground import *
from datetime import datetime,timezone
from .connection import CONNECTION

def callback(path):
    c=arm(path)["properties"]
    check(all(c.get(k)==v for k,v in FIELDS.items()) and not c.get("error") and not c.get("isSharedToAll"),"Connection mismatch")
    u=c["redirectUrl"]
    check(re.fullmatch(r"https://global\.consent\.azure-apim\.net/redirect/[a-f0-9]{32}",u),"Unexpected callback")
    return u

def setup(create):
    app=configure()
    root="applications/"+app["id"]
    existing=app["web"]["redirectUris"]
    original=callback(URL)
    check(original in existing,"Missing primary redirect")
    wanted=[original]
    for a in ALIASES:
        ready(a)
        url=URL.replace(PROJECT,SCOPES[a])
        current=call(ARM,url,optional=True)
        label=NAMES[a]+"-workiq"
        if current is None and create:
            check(not any(s["displayName"]==label for s in app["passwordCredentials"]),"Existing credential. Check prior operation")
            check(datetime.now(timezone.utc)<datetime(2026,12,22,tzinfo=timezone.utc),"Expired pilot")
            write(STAGE/(label+".starting"),dict(at=time.time()))
            secret=graph(root+"/addPassword",{"passwordCredential":{"displayName":label,"endDateTime":"2026-12-22T00:00:00Z"}})
            try:
                arm(url,{"properties":dict(FIELDS,credentials={"clientId":app["appId"],"clientSecret":secret["secretText"]})})
            except Failure as e:
                if 400<=e.status<500 and e.status not in (408,409,429):
                    graph(root+"/removePassword",{"keyId":secret["keyId"]})
                raise
            finally: del secret
        wanted.append(callback(url))
        print(a,"private connection verified")
    check(len(set(wanted))==3 and set(existing)<=set(wanted),"Unexpected application redirects")
    if create and len(existing)<3:
        check(graph(root+"?$select=web")["web"]["redirectUris"]==existing,"App changed")
        graph(root,{"web":{"redirectUris":wanted}},"PATCH")
    current=graph(root+"?$select=web,passwordCredentials")
    check(set(current["web"]["redirectUris"])==set(wanted),"Wrong callback set")
    for n in NAMES.values():
        cred,=[v for v in current["passwordCredentials"] if v["displayName"]==n+"-workiq"]
        check(cred["endDateTime"].startswith("2026-12-22T00:00:00"),"Wrong expiration")
    print("Three verified callbacks. Two temporary connection credentials.")
if __name__=="__main__":
    setup(sys.argv[1:]==["apply"])
