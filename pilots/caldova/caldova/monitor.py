"""Dedicated telemetry without enabling content recording."""
from .cloud import *
from .capacity import RG
LOG=RG+"/providers/Microsoft.OperationalInsights/workspaces/nuvei-caldova-logs"
INS=RG+"/providers/Microsoft.Insights/components/nuvei-caldova-insights"
def resource(rid,ver,props,create,loc="swedencentral",**extra):
    path=rid+"?api-version="+ver
    obj=call(ARM,path,optional=True)
    if create and not obj:
        call(ARM,path,dict(location=loc,tags=TAG,properties=props,**extra),"PUT")
        for _ in range(60):
            obj=call(ARM,path,optional=True)
            if obj and obj['properties'].get("provisioningState",obj['properties'].get('ProvisioningState','Succeeded')) in ("Succeeded","Failed"):break
            time.sleep(6)
    check(obj and obj["id"].lower()==rid.lower() and obj['tags']['workload']==TAG['workload'],"Resource identity mismatch")
    print("Verified",obj['name'])
    return obj
def monitor(create):
    project()
    log=resource(LOG,"2023-09-01",{"sku":{"name":"PerGB2018"},"retentionInDays":30,
         "workspaceCapping":{"dailyQuotaGb":0.1}},create)
    check(log["properties"]["workspaceCapping"]["dailyQuotaGb"]==0.1,"Check workspace limit")
    comp=resource(INS,"2020-02-02",{"Application_Type":"web","WorkspaceResourceId":LOG,
                "IngestionMode":"LogAnalytics"},create,kind="web")
    p=comp['properties']
    check(p["WorkspaceResourceId"].lower()==LOG.lower(),"Wrong logging workspace")
    path=PROJECT+"/connections/nuvei-caldova-insights"+API
    conns=call(ARM,PROJECT+"/connections"+API)["value"]
    check(all(c['properties']['category']!="AppInsights" or c["properties"]["target"].lower()==INS.lower() for c in conns),"Conflicting connection")
    obj=call(ARM,path,optional=True)
    if not obj and create:
        call(ARM,path,{"properties":{"category":"AppInsights","authType":"ApiKey","target":INS,
           "isSharedToAll":False,"isDefault":True,"credentials":{"key":p["ConnectionString"]},
           "metadata":{"ApiType":"Azure","ResourceId":INS,"displayName":comp['name'],
                       "ApplicationInsightsConnectionString":p["ConnectionString"]}}},"PUT")
        obj=call(ARM,path)
    check(obj and obj["properties"]["target"].lower()==INS.lower() and obj['properties']['isDefault'],"AppInsights linkage missing")
    print("Verified Foundry AppInsights link")
if __name__=="__main__":
    try:monitor(sys.argv[1:]==["apply"])
    except Failure as e:print(e);sys.exit(1)
