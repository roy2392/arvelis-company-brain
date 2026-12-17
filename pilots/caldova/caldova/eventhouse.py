"""Only immutable historical synthetic events. No user-controlled identity function."""
from .fabric import *
from pilot.index import SCHEMA
def kql(server,csl):
    mgmt=csl.startswith(".")
    h={"Authorization":"Bearer "+token("https://kusto.kusto.windows.net"),"Content-Type":"application/json"}
    raw=json.dumps({"db":DB,"csl":csl}).encode()
    url=server+'/v1/rest/'+('mgmt' if mgmt else 'query')
    try:
        with http.build_opener(NoRedirect).open(http.Request(url,raw,h),timeout=130) as response:doc=json.load(response)
    except urllib.error.HTTPError as e:
        print(e.code,e.read().decode()[:260])
        raise
    check("error" not in doc,"KQL error")
    table=doc["Tables"][0]
    check(all(isinstance(r,list) for r in table["Rows"]),"Partial failure")
    return [dict(zip([c["ColumnName"] for c in table["Columns"]],r)) for r in table["Rows"]]
def deploy():
    workspace()
    item=find("KQLDatabase",DB)
    check(item=="a4af59fc-f78e-4d78-bee1-69083f24ae63","Wrong database")
    p=fab(W+"/kqlDatabases/"+item,skill="eventhouse-cli")["properties"]
    check(p["parentEventhouseItemId"]==find("Eventhouse",EH),"Wrong eventhouse")
    url=p["queryServiceUri"]
    check(url=="https://trd-m8qy428rfktfsr0gma.z1.kusto.fabric.microsoft.com","Unexpected cluster")
    k=lambda cmd:kql(url,cmd)
    objects=k(".show tables | project TableName")
    if not any(r['TableName']=="PilotMetadata" for r in objects):
        k(".create table PilotMetadata ("+SCHEMA+")")
    schema=json.loads(k(".show table PilotMetadata schema as json")[0]["Schema"])
    check([x["Name"] for x in schema["OrderedColumns"]]==[f.split(":")[0].strip() for f in SCHEMA.split(",")],"Wrong schema")
    raw=(STAGE/"historical-replay-only.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest()==json.loads((STAGE/"manifest.json").read_text())['sha256']['historical-replay-only.json'],"Staging changed")
    events=json.loads(raw)
    if k("PilotMetadata | count")[0]["Count"]==0:
        k('.ingest inline into table PilotMetadata with (tags=\'["ingest-by:caldova-seed-v1"]\',ingestIfNotExists=\'["caldova-seed-v1"]\') <|\n'+"\n".join(",".join(map(str,e)) for e in events))
    for _ in range(10):
        rows=k("PilotMetadata | extend ExpiresOn=format_datetime(ExpiresOn, 'yyyy-MM-dd') | project RecordKey,Kind,Version,Disposition,OwnerKey,Area,SourceSystem,TargetField,ExpiresOn")
        if len(rows)==45:break
        time.sleep(4)
    check(sorted(list(r.values()) for r in rows)==sorted(events),"Unexpected stored records")
    result={"database":item,"records":len(rows),"routes":sum(x["Kind"]=="route" for x in rows),"historicalOnly":True}
    print(result)
    (HERE/"eventhouse.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":deploy()
