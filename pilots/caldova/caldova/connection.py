"""Single-project Work IQ OAuth connection. Pass secret only in memory."""
from .identity import configure,graph
from .cloud import *
from datetime import datetime,timezone,timedelta
CONNECTION="nuvei-workiq"
TARGET="https://workiq.svc.cloud.microsoft/mcp"
AUTH="https://login.microsoftonline.com/"+TENANT+"/oauth2/v2.0/"
URL=PROJECT+"/connections/"+CONNECTION+"?api-version=2025-04-01-preview"
FIELDS={"category":"RemoteTool","authType":"OAuth2","target":TARGET,"authorizationUrl":AUTH+"authorize",
        "tokenUrl":AUTH+"token","refreshUrl":AUTH+"token","scopes":["api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask","offline_access"]}

def connect(create=False):
    project()
    app=configure()
    item=call(ARM,URL,optional=True)
    if not item and create:
        check(not app.get("passwordCredentials"),"Existing credential requires reconciliation")
        path="applications/"+app["id"]
        expiry=(datetime.now(timezone.utc)+timedelta(days=7)).isoformat().replace("+00:00","Z")
        credential=graph(path+"/addPassword",{"passwordCredential":{"displayName":"Nuvei Foundry Work IQ pilot","endDateTime":expiry}})
        try:
            call(ARM,URL,{"properties":dict(FIELDS,credentials={"clientId":app["appId"],"clientSecret":credential["secretText"]})},"PUT")
        except Failure as e:
            if 400<=e.status<500 and e.status!=409:
                graph(path+"/removePassword",{"keyId":credential["keyId"]})
            raise
        finally: del credential
        item=call(ARM,URL)
    check(item and item["properties"]["target"]==TARGET,"Connection not found")
    p=item["properties"]
    print("Foundry connection",p["category"],p["authType"],"properties",sorted(p.keys()))
    print("metadata keys",list((p.get("metadata") or {}).keys()))
    print("OAuth fields matched",[k for k in FIELDS if p.get(k)==FIELDS[k]])
    check(all(p.get(k)==v for k,v in FIELDS.items()) and not p.get("error") and not p.get("isSharedToAll"),"OAuth settings mismatch")
    import re
    redirect=p.get("redirectUrl","")
    check(re.fullmatch(r"https://global\.consent\.azure-apim\.net/redirect/[a-f0-9]{32}",redirect),"Unexpected callback")
    path="applications/"+app["id"]
    if create and not app["web"]["redirectUris"]:
        graph(path,{"web":{"redirectUris":[redirect]}},"PATCH")
    actual=graph(path+"?$select=web")["web"]["redirectUris"]
    expected=[redirect]
    if len(actual)>1:
        from .playground import SCOPES
        for scope in SCOPES.values():
            props=call(ARM,URL.replace(PROJECT,scope))["properties"]
            check(all(props.get(k)==v for k,v in FIELDS.items()) and not props.get("isSharedToAll"),"Unexpected connection")
            check(re.fullmatch(r"https://global\.consent\.azure-apim\.net/redirect/[a-f0-9]{32}",props["redirectUrl"]),"Unexpected redirect")
            expected.append(props["redirectUrl"])
    check(len(set(expected))==len(expected) and sorted(actual)==sorted(expected),"OAuth callback unverified")
    print("Verified project callbacks",len(actual))
    return p
if __name__=="__main__":
    try: connect(sys.argv[1:]==["apply"])
    except Failure as e:print("Connection failed",e);sys.exit(1)
