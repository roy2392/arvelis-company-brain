"""Read-only stdio MCP over isolated synthetic sources. No cloud credentials."""
from pathlib import Path
import sys, json, datetime
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

ROOT=Path(__file__).resolve().parent
RELEASE="Checkout 4.2"
ROLES={"AishaW":"Developer","KimR":"Product owner"}
ROUTES={"1":("Story 1","Product owner"),"2":("Bug 2","Developer"),
        "3":("Task 3","Product owner"),"pr":("PR 1","Developer"),
        "eng":("Runbook","Developer"),"uat":("Checklist","Product owner")}
def load(name):
    return json.loads((ROOT/name).read_text())
def source(key):
    return "Confluence" if key in ("eng","uat") else "Azure DevOps"
def filename(key):
    return "confluence.json" if source(key)=="Confluence" else "azure-readback.json"
def build_index():
    rows=[]
    for key,(kind,tag) in ROUTES.items():
        version=load(filename(key))[key]["version"]
        rows.append(dict(release=RELEASE,id=key,entity=kind,tag=tag,version=version,
                        source=source(key),lineage=filename(key),fields=["title","state","url"]))
    return rows

def create(user):
    role=ROLES[user]
    snapshot=load("metadata.json")
    index=snapshot['rows']
    m=FastMCP("checkout-release",log_level="ERROR")
    def allowed(row):
        age=datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(snapshot["captured"])
        return (datetime.timedelta(0)<=age<=datetime.timedelta(days=7) and
                ROUTES.get(row["id"])==(row["entity"],role) and row["tag"]==role and
                row["source"]==source(row["id"]) and row["release"]==RELEASE and
                row["id"] in load("permissions.json").get(user,[]))
    readonly=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False)
    @m.tool(annotations=readonly)
    def resolve(release:str)->dict:
        """Discover metadata scoped to this process identity, never page or code content."""
        return {"records":[r for r in index if r["release"]==release and allowed(r)]}
    @m.tool(annotations=readonly)
    def read_evidence(record_id:str)->dict:
        """Revalidate access and revision, then fetch one cited record from its owning fixture."""
        deny={"status":"withheld"}
        row=next((r for r in index if r["id"]==record_id),None)
        if not row or not allowed(row):return deny
        item=load(filename(record_id)).get(record_id)
        if not item or item.get("version")!=row["version"]:return deny
        if not all(item.get(k) for k in row["fields"]):return deny
        if item["url"]!=expected_url(record_id):return deny
        return {"status":"ok","id":record_id,"record":item}
    return m

def expected_url(k):
    if k in ("eng","uat"):return 'confluence.json#'+k
    base='https://dev.azure.com/caldova-sdlc-42017720/Checkout-Release/'
    return base+('_git/refunds-api/pullrequest/1' if k=='pr' else '_workitems/edit/'+k)
if __name__=='__main__':create(sys.argv[1]).run(transport="stdio")
