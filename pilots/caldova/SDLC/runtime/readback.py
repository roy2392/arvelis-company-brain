from caldova.cloud import FAB, call, Failure
from .discover import WS, OID, INFO
from .gateway import subjects,ALIASES
from concurrent.futures import ThreadPoolExecutor
def audit_item(x):
    kind,item=x
    try:
        m=call(FAB,f'/v1/admin/workspaces/{WS}/items/{item}/users?type={kind}')
        print(kind, list(m))
        for obj in m.get('accessDetails',[]):
            if obj['principal']['id'] in subjects():
                print(kind,ALIASES[subjects().index(obj['principal']['id'])],obj['itemAccessDetails'])
    except Failure as e:print(kind,e.status,e.code)
if __name__=='__main__':
    with ThreadPoolExecutor(2) as pool:list(pool.map(audit_item,[('Ontology',OID),('Lakehouse',INFO['lakehouse'])]))
