from .discover import INFO,WS,OID,probe,get,check,build_opener,NoRedirect,Request,HTTPError,json
from .agents import execute
from caldova.cloud import FAB

def check_access(a):
    headers={'Authorization':'Bearer '+get(a,FAB),'x-ms-fabric-skill':'fabriciq-ontology-cli'}
    for name,target in [('model',OID),('lake',INFO['lakehouse'])]:
        req=Request(f'{FAB}/v1/workspaces/{WS}/items/{target}',headers=headers)
        try:
            with build_opener(NoRedirect).open(req,timeout=30) as res:print(a,name,res.status,json.load(res)['displayName'])
        except HTTPError as e:print(a,name,e.code,e.read(180))
    try:probe(a)
    except Exception as e:print(a,type(e).__name__,str(e)[:180])
if __name__=='__main__':execute(check_access)
