"""Stage private, per-portfolio projections. This does not grant Fabric access."""
from .identity import identities,ALIASES
from .cloud import *
from pilot.model import generate,validate
from pilot.index import events
from pilot.ontology import definition
from pilot.fabric import WS,LH
from tempfile import TemporaryDirectory
import hashlib,os,shutil
import pyarrow as pa
import pyarrow.parquet as parquet

OUTPUT=HERE.parent/".venv"/"caldova-fabric"
def scope(data,key):
    check(key in ("A","B"),"Invalid portfolio")
    accounts=[x for x in data["accounts"] if x["OwnerId"]==key and x["Region"]=="EMEA"]
    ids={x["AccountId"] for x in accounts}
    return {"owners":[o for o in data["owners"] if o["OwnerId"]==key],"accounts":accounts,
            **{k:[x for x in data[k] if x["AccountId"] in ids] for k in ["contracts","usage_daily"]}}
def calculate(rows):
    result={}
    for c in rows["contracts"]:
        if not "2027-01-01"<=c["RenewalDate"]<"2027-04-01": continue
        obs=sorted([(x["DayIso"],x["ActiveUsers"]) for x in rows["usage_daily"] if x["AccountId"]==c["AccountId"]])
        check(len(obs)==len({o[0] for o in obs})==90 and obs[0][0]=="2026-08-07" and obs[-1][0]=="2026-11-04","Invalid usage series")
        if obs[-1][1]<obs[0][1]:
            check(c["ContractId"] not in result,"Duplicate contract")
            result[c["ContractId"]]=c["ArrUsd"]
    return sum(result.values())
def stage():
    _,users=identities()
    data=generate()
    for i,row in enumerate(data["owners"]):
        check(row["OwnerId"]==("A","B")[i],"Unexpected owner order")
        row.update(OwnerName=ALIASES[i],Origin="Caldova synthetic assignment")
    validate(data)
    views={k:scope(data,k) for k in ("A","B")}
    check([calculate(views[k]) for k in ("A","B")]==[114000,42000],"Answer mismatch")
    check(not ({a["AccountId"] for a in views["A"]["accounts"]}&{b["AccountId"] for b in views["B"]["accounts"]}),"Overlap")
    info={"tenant":TENANT,"principals":dict(zip(("A","B"),users)),"tables":{}}
    check(not OUTPUT.exists(),"Preserve existing build")
    with TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        root=Path(tmp)
        for group,tables in {"private":data,**views}.items():
            for table,rows in tables.items():
                path=root/group/table
                path.mkdir(parents=True)
                parquet.write_table(pa.Table.from_pylist(rows),path/"input.parquet",compression="snappy")
                restored=parquet.read_table(path/"input.parquet").to_pylist()
                check(restored==rows,"Parquet roundtrip failed")
                info["tables"][group+"/"+table]=len(rows)
        src=definition()
        src["expressions.tmdl"]=src["expressions.tmdl"].replace(WS,"__CALDOVA_WORKSPACE__").replace(LH,"__CALDOVA_LAKEHOUSE__")
        src["rules/SimulatedAccess.tmdl"]=src["rules/SimulatedAccess.tmdl"].replace("Require matching simulated owner and EMEA region before aggregation.","Require the authenticated user's source-filtered EMEA portfolio before aggregation.")
        check(WS not in str(src) and LH not in str(src),"Old bindings")
        (root/"ontology.template.json").write_text(json.dumps(src))
        history=list(events(data))
        check(len(history)==45,"Missing historical test rows")
        (root/"historical-replay-only.json").write_text(json.dumps(history))
        info["sha256"]={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
        (root/"manifest.json").write_text(json.dumps(info,indent=2))
        shutil.move(str(root),str(OUTPUT))
    print("Verified",len(info["tables"]),"Parquet inputs, 2 disjoint portfolios, 45 historical events, 8-entity ontology template")
if __name__=="__main__": stage()
