"""Expose only the non-personal renewal rules. No caller data in shared routes."""
from .capacity import RG
from .cloud import *
SERVICE=RG+"/providers/Microsoft.ApiManagement/service/nuvei-caldova-42017720"
VER="?api-version=2024-05-01"
PUBLIC="https://nuvei-caldova-42017720.azure-api.net"
APIID=SERVICE+"/apis/nuvei-policy"
OP=APIID+"/operations/renewal-definition"
KEY=SERVICE+"/subscriptions/nuvei-policy-read"
RULES={"version":1,"scenario":"synthetic-renewal","region":"EMEA","asOf":"2026-11-04",
       "renewalQuarter":"2027-Q1","metric":"dailyActiveUsers","condition":"last < first",
       "windowStart":"2026-08-07","distinctDays":90,"generatedDays":83,"amount":"ARR USD once per renewing contract",
       "identity":"current delegated user only","evidence":"required","containsBusinessRecords":False}
def ensure(path,props,create):
    r=call(ARM,path+VER,optional=True)
    if not r and create:
        call(ARM,path+VER,{"properties":props},"PUT",headers={"If-None-Match":"*"})
        for _ in range(18):
            r=call(ARM,path+VER,optional=True)
            if r:break
            time.sleep(4)
    check(r and r['id'].lower()==path.lower(),"Unexpected resource "+path.split("/")[-1])
    return r["properties"]
def request(key=None):
    req=http.Request(PUBLIC+"/nuvei/policy/renewals",headers={"Ocp-Apim-Subscription-Key":key} if key else {})
    try:
        with http.build_opener(NoRedirect).open(req,timeout=25) as res:
            return res.status,json.load(res)
    except urllib.error.HTTPError as e:return e.code,None
def deploy(create=False):
    svc=call(ARM,SERVICE+VER)
    check(svc["tags"]==TAG and svc["properties"]["gatewayUrl"]==PUBLIC and svc["sku"]["name"]=="Consumption","Unexpected gateway")
    a=ensure(APIID,{"displayName":"Nuvei pilot definitions","path":"nuvei/policy","protocols":["https"],"subscriptionRequired":True},create)
    check(a["subscriptionRequired"] and a["path"]=="nuvei/policy" and not a.get("serviceUrl"),"Invalid service")
    o=ensure(OP,{"displayName":"Read synthetic renewal calculation rules","method":"GET","urlTemplate":"/renewals"},create)
    check(o['method']=='GET' and o['urlTemplate']=="/renewals","Unexpected operation")
    rules=json.dumps(RULES).replace("<","&lt;")
    policy=('<policies><inbound><base /><return-response><set-status code="200" reason="OK" />'
        '<set-header name="Content-Type" exists-action="override"><value>application/json</value></set-header>'
        '<set-body>'+rules+'</set-body></return-response></inbound><backend><base /></backend>'
        '<outbound><base /></outbound><on-error><base /></on-error></policies>')
    ensure(OP+"/policies/policy",{"format":"rawxml","value":policy},create)
    s=ensure(KEY,{"displayName":"Nuvei pilot rule reader","scope":"/apis/nuvei-policy","state":"active","allowTracing":False},create)
    check(s["scope"].endswith("/apis/nuvei-policy") and s["state"]=="active","Unexpected key scope")
    print("Rule endpoint and scoped subscription verified")
    key=call(ARM,KEY+"/listSecrets"+VER,method="POST")["primaryKey"]
    for _ in range(5):
        status,_=request()
        if status==401:
            code,content=request(key)
            if code==200:
                check(content==RULES,"Unexpected rule content")
                print("Verified anonymous denial 401 and authorized rule 200")
                return
            print("Gateway propagation",status,code)
        else: print("Unauthenticated status",status)
        time.sleep(9)
    raise ValueError("Gateway response unconfirmed")
if __name__=="__main__":
    try: deploy(sys.argv[1:]==["apply"])
    except Failure as e:print(e,e.message[:160]);sys.exit(1)
