"""Apply the approved 25-part Caldova definition once and verify its live bindings."""
from .fabric import *
from .author import setting
def deploy(create=False):
    workspace()
    s=setting()
    check(s["enabled"] and [g["graphId"] for g in s["enabledSecurityGroups"]]==["cea4d8e3-7f1f-435b-a5f5-cc2158fe97ed"],"Check authors")
    lake=find("Lakehouse",LAKE)
    check(lake==json.loads((HERE/"onelake-private.json").read_text())["lakehouse"],"Lakehouse changed")
    raw=(STAGE/"ontology.template.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest()==json.loads((STAGE/"manifest.json").read_text())["sha256"]["ontology.template.json"],"Template changed")
    parts=json.loads(raw)
    parts["expressions.tmdl"]=parts["expressions.tmdl"].replace("__CALDOVA_WORKSPACE__",WS).replace("__CALDOVA_LAKEHOUSE__",lake)
    check(len(parts)==25 and WS+"/"+lake in parts["expressions.tmdl"],"Bindings incomplete")
    oid=find("Ontology",ONTO,False)
    if not oid and create:
        payload={"parts":[{"path":k,"payloadType":"InlineBase64","payload":base64.b64encode(v.encode()).decode()} for k,v in parts.items()]}
        oid=create_item(payload)
    check(oid,"No ontology")
    obj=fab(W+"/items/"+oid+"/getDefinition",method="POST")
    (STAGE/"ontology-readback.json").write_text(json.dumps(obj))
    files={p["path"]:base64.b64decode(p["payload"]).decode("utf-8-sig") for p in obj["definition"]["parts"] if p["path"].endswith(".tmdl")}
    check(WS+"/"+lake in files["expressions.tmdl"],"Wrong binding")
    for k in parts:
        check(k in files,"Missing "+k)
        if k.startswith("entities/"):
            check(all(x.strip() in files[k] for x in parts[k].splitlines() if x.strip().startswith(("backingTable:","keyProperty:","valueColumn:"))),"Wrong entity "+k)
    r={"id":oid,"workspace":WS,"lakehouse":lake,"parts":len(files),"entities":sum(k.startswith('entities/') for k in files),"relationships":files["entityRelationships.tmdl"].count("entityRelationship "),"rules":sum(k.startswith("rules/") for k in files)}
    print(r)
    check((r["entities"],r["relationships"],r["rules"])==(8,5,3),"Unexpected model")
    (HERE/"ontology.json").write_text(json.dumps(r,indent=2)+"\n")
def create_item(payload):
    marker=STAGE/"ontology-create-started"
    with marker.open("x") as f:f.write(str(time.time()))
    return create("Ontology",ONTO,"items",type="Ontology",definition=payload)
if __name__=="__main__":deploy(sys.argv[1:]==["create"])
