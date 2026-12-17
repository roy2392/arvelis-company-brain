"""Bound to the isolated pilot. Uploads use create-only semantics."""
import json, subprocess, hashlib, base64, functools
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor
from .model import HERE, TABLES

WS="e8c45168-db2c-4a66-abd3-1f30d20dd138"
LH="286e332f-4172-4bf8-b591-a354dda26138"
DB="NuveiBrainPilot"
KUSTO="https://trd-h99e2642xhxd8uk0g4.z3.kusto.fabric.microsoft.com"
BLOB=f"https://onelake.blob.fabric.microsoft.com/{WS}/{LH}/Tables/dbo/"
SUB="0a1c7016-102c-4d54-a8e6-f07bee047531"


@functools.lru_cache
def token(resource):
    return subprocess.check_output(["az","account","get-access-token","--subscription",SUB,
        "--resource",resource,"--query","accessToken","-o","tsv"],text=True).strip()


def query(csl,management=False):
    headers={"Authorization":"Bearer "+token('https://kusto.kusto.windows.net'),"Content-Type":"application/json"}
    raw=json.dumps({"db":DB,"csl":csl}).encode()
    request=Request(KUSTO+'/v1/rest/'+('mgmt' if management else 'query'),data=raw,headers=headers)
    try:
        with urlopen(request,timeout=90) as response:
            result=json.load(response)
    except HTTPError as e:
        err=json.load(e)['error']
        raise RuntimeError(err.get('@message',err['message'])[:500]) from None
    t=result['Tables'][0]
    if any(isinstance(r,dict) for r in t['Rows']):
        raise RuntimeError("Partial query failure")
    return [dict(zip([c['ColumnName'] for c in t['Columns']],row)) for row in t['Rows']]


def blob(path, data=None):
    headers={'Authorization':'Bearer '+token('https://storage.azure.com'),'x-ms-version':'2023-11-03'}
    if data is not None:
        headers.update({'If-None-Match':'*','x-ms-blob-type':'BlockBlob','Content-Type':'application/octet-stream',
                        'Content-MD5':base64.b64encode(hashlib.md5(data).digest()).decode()})
    req=Request(BLOB+path,headers=headers,data=data,method='GET' if data is None else 'PUT')
    try:
        with urlopen(req,timeout=75) as resp:
            return resp.read()
    except HTTPError as e:
        if data is not None and e.code == 412:
            return
        raise RuntimeError((path,e.code,e.read()[:220])) from None


def upload(table):
    root=HERE/'delta'
    files=list((root/table).glob('*.parquet'))+[root/table/'_delta_log'/'00000000000000000000.json']
    if len(files)!=2:
        raise ValueError("Expected one data part and one commit per pilot table")
    checks={}
    for f in files:
        key=f.relative_to(root).as_posix()
        raw=f.read_bytes()
        blob(key,raw)
        echoed=blob(key)
        if raw!=echoed:
            raise RuntimeError('Different existing pilot file '+key)
        checks[key]=hashlib.sha256(echoed).hexdigest()
        output=HERE/'verify'/key
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_bytes(echoed)
    print(table,'verified',flush=True)
    return checks


if __name__=='__main__':
    token('https://storage.azure.com')
    with ThreadPoolExecutor(4) as pool:
        results=list(pool.map(upload,TABLES))
    (HERE/'evidence'/'checksums.json').write_text(json.dumps(results,indent=2))


def ontology_readback(item_id):
    """Fetch the current TMDL via Fabric, keeping operation polling on the Fabric host."""
    import time
    from uuid import UUID

    host = "https://api.fabric.microsoft.com"
    headers = {"Authorization": "Bearer " + token(host),
               "x-ms-fabric-skill": "fabriciq-ontology-cli"}
    def read(path, method="GET"):
        req = Request(host + "/v1/" + path, headers=headers, method=method)
        with urlopen(req, timeout=75) as response:
            raw = response.read()
            return response.status, response.headers, json.loads(raw) if raw else {}

    code, meta, body = read(f"workspaces/{WS}/items/{UUID(item_id)}/getDefinition", "POST")
    if code == 202:
        operation = "operations/" + str(UUID(meta["x-ms-operation-id"]))
        for _ in range(10):
            time.sleep(max(1, int(meta.get("Retry-After", 5))))
            _, meta, state = read(operation)
            if state["status"] == "Succeeded":
                code, _, body = read(operation + "/result")
                break
            if state["status"] not in {"NotStarted", "Running"}:
                raise RuntimeError("Ontology read failed with status " + state["status"])
        else:
            raise TimeoutError("Ontology definition unavailable")
    if code != 200 or not body.get("definition", {}).get("parts"):
        raise ValueError("Missing Fabric ontology definition")
    return body
