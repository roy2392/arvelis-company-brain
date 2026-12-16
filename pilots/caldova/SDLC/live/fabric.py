"""Create only isolated Checkout items. Identical remote data is a no-op."""

from .model import *
from caldova.fabric import (
    workspace,
    fab,
    find,
    EH,
    WS,
    W,
    token,
    NoRedirect,
    http,
    uuid,
)
from caldova.capacity import HEART, STAMP, state, read
from caldova.onelake import blob
import time, io, re, sys
import pyarrow as pa, pyarrow.parquet as pq

HERE = ROOT / "live"
LAKE = "CheckoutSDLCData"
DB = "CheckoutSDLC"
MODEL = "CheckoutSDLCModel"
SK = "eventhouse-cli"
HASH = "0e45ab0add04944db422fa36920aaa23a27973cead00e24c9980ed19a758b281"
DATA = json.loads((HERE / "snapshot.json").read_text())
check(digest(DATA) == HASH, "Re-verify source snapshot")
validate(DATA)


def ensure():
    workspace()
    check(
        state(read()) == "Active"
        and HEART.read_text().startswith(STAMP.read_text() + " ")
        and time.time() < int(STAMP.read_text()) - 120,
        "Check dedicated capacity timer",
    )


def provision(kind, name, path, skill, **kw):
    item = find(kind, name, False)
    mark = HERE / (name + (".v2" if kind == "KQLDatabase" else "") + ".receipt")
    if not item:
        with mark.open("x") as f:
            f.write(HASH)
        fab(
            W + "/" + path,
            {
                **({"type": kind} if path == "items" else {}),
                "displayName": name,
                "description": "Checkout 4.2 synthetic release metadata only. SDLC pilot.",
                **kw,
            },
            result=False,
            skill=skill,
        )
        for _ in range(15):
            item = find(kind, name, False)
            if item:
                break
            time.sleep(3)
    check(item and mark.read_text() == HASH, "Unverified target")
    meta = fab(W + "/items/" + item, skill=skill)
    check(
        meta["type"] == kind
        and meta["displayName"] == name
        and meta["description"].startswith("Checkout 4.2 synthetic"),
        "Unexpected item",
    )
    return item


def database():
    eh = find("Eventhouse", EH)
    check(eh == "4db08834-3605-444d-a757-74bdddd887e5", "Incorrect parent")
    return provision(
        "KQLDatabase",
        DB,
        "kqlDatabases",
        SK,
        creationPayload={"databaseType": "ReadWrite", "parentEventhouseItemId": eh},
    )


def lakehouse():
    return provision(
        "Lakehouse",
        LAKE,
        "lakehouses",
        "fabriciq-ontology-cli",
        creationPayload={"enableSchemas": True},
    )


def delta(lake, t):
    rows = DATA[t]
    buf = io.BytesIO()
    tab = pa.Table.from_pylist(rows)
    pq.write_table(tab, buf, compression="snappy")
    content = buf.getvalue()
    name = "part-" + hashlib.sha256(content).hexdigest()[:32] + ".parquet"
    fields = [dict(name=n, type="string", nullable=True, metadata={}) for n in rows[0]]
    ms = int(datetime.fromisoformat(rows[0]["CapturedUtc"]).timestamp() * 1000)
    md = dict(
        id=str(uuid.uuid5(uuid.NAMESPACE_URL, WS + "/" + lake + "/" + t)),
        format={"provider": "parquet", "options": {}},
        schemaString=json.dumps({"type": "struct", "fields": fields}),
        partitionColumns=[],
        createdTime=ms,
        configuration={},
    )
    log = [
        {
            "commitInfo": {
                "timestamp": ms,
                "operation": "WRITE",
                "operationParameters": {"mode": "ErrorIfExists"},
            }
        },
        {"protocol": {"minReaderVersion": 1, "minWriterVersion": 2}},
        {"metaData": md},
        {
            "add": {
                "path": name,
                "size": len(content),
                "partitionValues": {},
                "modificationTime": ms,
                "dataChange": True,
                "stats": json.dumps(
                    {"numRecords": len(rows), "nullCount": {k: 0 for k in rows[0]}}
                ),
            }
        },
    ]
    for path, raw in [
        (name, content),
        (
            "_delta_log/00000000000000000000.json",
            "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in log).encode(),
        ),
    ]:
        key = t + "/" + path
        try:
            actual = blob(lake, key)
        except HTTPError as e:
            if e.code != 404:
                raise
            blob(lake, key, raw)
            actual = blob(lake, key)
        check(actual == raw, "Existing data differs")
        if path == name:
            check(pq.read_table(io.BytesIO(actual)).to_pylist() == rows, "Row mismatch")
    return t, len(rows)


def cluster(db):
    info = fab(W + "/kqlDatabases/" + db, skill=SK)["properties"]
    check(
        info["parentEventhouseItemId"] == find("Eventhouse", EH)
        and info["queryServiceUri"]
        == "https://trd-m8qy428rfktfsr0gma.z1.kusto.fabric.microsoft.com",
        "Unexpected Eventhouse",
    )
    return info["queryServiceUri"]


def kql(url, csl):
    headers = {
        "Authorization": "Bearer " + token("https://kusto.kusto.windows.net"),
        "Content-Type": "application/json",
    }
    route = "mgmt" if csl.startswith(".") else "query"
    req = http.Request(
        url + "/v1/rest/" + route, json.dumps({"db": DB, "csl": csl}).encode(), headers
    )
    try:
        with http.build_opener(NoRedirect()).open(req, timeout=75) as response:
            r = json.load(response)
    except HTTPError as e:
        print(e.code, e.read(210))
        raise
    check("error" not in r and r.get("Tables"), "KQL failure")
    table = r["Tables"][0]
    return [
        dict(zip([c["ColumnName"] for c in table["Columns"]], v, strict=True))
        for v in table["Rows"]
    ]


def index(db):
    url = cluster(db)
    k = lambda c: kql(url, c)
    rows = list(flatten(DATA))
    cols = list(rows[0])
    if "ReleaseMetadata" not in [
        r["TableName"] for r in k(".show tables | project TableName")
    ]:
        k(
            ".create table ReleaseMetadata ("
            + ",".join(n + ":string" for n in cols)
            + ")"
        )
    schema = json.loads(k(".show table ReleaseMetadata schema as json")[0]["Schema"])[
        "OrderedColumns"
    ]
    check(
        [c["Name"] for c in schema] == cols
        and all(c["CslType"] == "string" for c in schema),
        "Schema mismatch",
    )
    if not k("ReleaseMetadata | count")[0]["Count"]:
        check(
            all(not any(x in v for x in ',\r\n"') for r in rows for v in r.values()),
            "Unsafe inline field",
        )
        tag = HASH[:24]
        k(
            f""".ingest inline into table ReleaseMetadata with (tags='["ingest-by:{tag}"]',ingestIfNotExists='["{tag}"]') <|
"""
            + "\n".join(",".join(row.values()) for row in rows)
        )
    for _ in range(12):
        actual = k("ReleaseMetadata | project " + ",".join(cols))
        if len(actual) == len(rows):
            break
        time.sleep(4)
    check(
        sorted(map(digest, rows)) == sorted(map(digest, actual)),
        "Eventhouse read-back differs",
    )
    return len(actual)


def deploy():
    ensure()
    with ThreadPoolExecutor(4) as pool:
        db = pool.submit(database)
        lake = lakehouse()
        print("Lakehouse", lake, flush=True)
        token("https://storage.azure.com")
        counts = dict(pool.map(lambda n: delta(lake, n), DATA))
        print("Verified OneLake", counts, flush=True)
        db = db.result()
    print("Database", db, flush=True)
    n = index(db)
    info = dict(
        workspace=WS,
        lakehouse=lake,
        kqlDatabase=db,
        counts=counts,
        metadata=n,
        snapshot=HASH,
    )
    (HERE / "fabric.json").write_text(json.dumps(info, indent=2) + "\n")
    print("Verified Eventhouse", n)


if __name__ == "__main__" and sys.argv[1:] == ["deploy"]:
    deploy()
