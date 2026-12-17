"""Create-only, single-file Delta snapshots for the synthetic Caldova workspace."""
from .fabric import *
import pyarrow.parquet as pq
import pyarrow as pa
import io
from .stage import calculate,scope
def manifest(): return json.loads((STAGE/"manifest.json").read_text())
def blob(lake,key,data=None):
    check(re.fullmatch(r'[a-z_]+/(?:_delta_log/00000000000000000000.json|part-[0-9a-f]{32}.parquet)',key),"Unexpected path")
    url="https://onelake.blob.fabric.microsoft.com/"+WS+"/"+lake+"/Tables/dbo/"+key
    h={"Authorization":"Bearer "+token("https://storage.azure.com"),"x-ms-version":"2023-11-03"}
    if data is not None:
        h.update({"If-None-Match":"*","x-ms-blob-type":"BlockBlob","Content-Type":"application/octet-stream",
           "Content-MD5":base64.b64encode(hashlib.md5(data).digest()).decode()})
    try:
        with http.build_opener(NoRedirect).open(http.Request(url,data,headers=h,method="PUT" if data is not None else "GET"),timeout=90) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        if e.code==412 and data is not None:return
        print(key,e.code,e.headers.get("x-ms-error-code"))
        raise
def upload(lake,group,table):
    key=group+"/"+table+"/input.parquet"
    raw=(STAGE/key).read_bytes()
    h=hashlib.sha256(raw).hexdigest()
    check(h==manifest()["sha256"][key],"Staging file changed")
    rows=pq.read_table(io.BytesIO(raw))
    name="part-"+h[:32]+".parquet"
    stamp=int((STAGE/key).stat().st_mtime*1000)
    fields=[dict(name=f.name,type={"string":"string","int64":"long"}[str(f.type)],nullable=True,metadata={}) for f in rows.schema]
    meta=dict(id=str(uuid.uuid5(uuid.NAMESPACE_URL,WS+"/"+lake+"/"+table)),format={"provider":"parquet","options":{}},
      schemaString=json.dumps({"type":"struct","fields":fields}),partitionColumns=[],createdTime=stamp,configuration={})
    records=[{"commitInfo":{"timestamp":stamp,"operation":"WRITE","operationParameters":{"mode":"ErrorIfExists"}}},
       {"protocol":{"minReaderVersion":1,"minWriterVersion":2}},{"metaData":meta},
       {"add":{"path":name,"size":len(raw),"partitionValues":{},"modificationTime":stamp,"dataChange":True,
         "stats":json.dumps({"numRecords":len(rows),"nullCount":{f.name:rows[f.name].null_count for f in rows.schema}})}}]
    log="".join(json.dumps(x,separators=(",",":"))+"\n" for x in records).encode()
    for part,content in [(name,raw),("_delta_log/00000000000000000000.json",log)]:
        dest=table+"/"+part
        blob(lake,dest,content)
        actual=blob(lake,dest)
        check(content==actual,"Conflicting remote file "+dest)
        if part==name:result=pq.read_table(io.BytesIO(actual)).to_pylist()
    check(len(result)==manifest()["tables"][group+"/"+table],"Count mismatch")
    print("Verified",group,table,len(result),flush=True)
    return table,result
def publish(group="private"):
    workspace()
    check(group in ("private","A","B") and manifest()["tenant"]==TENANT,"Bad target")
    name=LAKE if group=="private" else "NuveiRenewal"+{"A":"Aisha","B":"Kim"}[group]
    lake=find("Lakehouse",name)
    if group=="private":check(lake=="a2759026-0b65-4a32-865e-c64823ac3f57","Unexpected target")
    paths=[k.split("/")[1] for k in manifest()["tables"] if k.startswith(group+"/")]
    token("https://storage.azure.com")
    with ThreadPoolExecutor(4) as pool: data=dict(pool.map(lambda table:upload(lake,group,table),paths))
    amounts={x:calculate(scope(data,x)) for x in ("A","B") if group in ("private",x)}
    check(all(amt=={"A":114000,"B":42000}[x] for x,amt in amounts.items()),"Wrong ARR")
    info=dict(lakehouse=lake,workspace=WS,counts={k:len(x) for k,x in data.items()},amounts=amounts)
    print(info)
    (HERE/("onelake-"+group+".json")).write_text(json.dumps(info,indent=2)+"\n")
if __name__=="__main__":publish(sys.argv[1])
