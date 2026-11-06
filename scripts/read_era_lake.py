import sys, json, urllib.request, urllib.parse, io
import pyarrow.parquet as pq
from fabric_api import token, WS, CONFIG
LH=CONFIG['source_crm_lakehouse_id']
ROOT='https://onelake.dfs.fabric.microsoft.com/'+WS
HDR={'Authorization':'Bearer '+token('https://storage.azure.com/'),'x-ms-version':'2023-11-03'}
def read(path):
    return urllib.request.urlopen(urllib.request.Request(ROOT+'/'+path,headers=HDR),timeout=60).read()
def ls(path):
    u=ROOT+'?'+urllib.parse.urlencode({'resource':'filesystem','directory':path,'recursive':'false'})
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=HDR),timeout=60))['paths']
def table(name):
    root=LH+'/Tables/dbo/'+name
    logs=sorted(p['name'] for p in ls(root+'/_delta_log') if p['name'].endswith('.json'))
    if not logs or not logs[0].endswith('00000000000000000000.json'):
        raise RuntimeError('Checkpoint-aware reader required; refusing partial table read')
    active={}
    for log in logs:
        for line in read(log).decode().splitlines():
            x=json.loads(line)
            if 'add' in x:active[x['add']['path']]=x['add']
            if 'remove' in x:active.pop(x['remove']['path'],None)
    out=[]
    for file in active:out.extend(pq.read_table(io.BytesIO(read(root+'/'+file))).to_pylist())
    return out
if __name__=='__main__':
    import pathlib
    for name in sys.argv[1:]:
        rows=table(name)
        pathlib.Path('work/'+name+'.json').write_text(json.dumps(rows,default=str))
        print(name,'rows',len(rows),'columns',list(rows[0]) if rows else [])
        for row in rows[:2]:
            print({k:(v[:1800] if isinstance(v,str) else v) for k,v in row.items() if k in ['id','title','body','source','source_id','account_key','evidence_key']})
