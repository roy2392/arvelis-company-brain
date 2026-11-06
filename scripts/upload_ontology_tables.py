import sys,json,pathlib,urllib.request,urllib.error,hashlib,base64,time
from fabric_api import token,WS,CONFIG
item=CONFIG['engineering_lakehouse']
root='https://onelake.blob.fabric.microsoft.com/'+WS+'/'+item['id']+'/Tables/'
hdr={'Authorization':'Bearer '+token('https://storage.azure.com/'),'x-ms-version':'2023-11-03'}
source=pathlib.Path('data/engineering')
records=[]
for table in sorted(p for p in source.iterdir() if p.is_dir()):
    files=sorted(table.rglob('*.parquet'))+sorted((table/'_delta_log').glob('*.json'))
    for p in files:
        rel=p.relative_to(source).as_posix();data=p.read_bytes();md5=base64.b64encode(hashlib.md5(data).digest()).decode()
        h={**hdr,'x-ms-blob-type':'BlockBlob','Content-Type':'application/octet-stream',
           'Content-MD5':md5,'If-None-Match':'*'}
        try:
            with urllib.request.urlopen(urllib.request.Request(root+rel,data=data,headers=h,method='PUT'),timeout=120) as r:status=r.status
        except urllib.error.HTTPError as e:
            if e.code!=412:raise RuntimeError(str(e.code)+' '+e.read().decode()) from None
            status=e.code
        with urllib.request.urlopen(urllib.request.Request(root+rel,headers=hdr,method='HEAD'),timeout=60) as r:
            assert int(r.headers['Content-Length'])==len(data),(rel,r.headers)
            assert r.headers.get('Content-MD5')==md5,(rel,'checksum mismatch')
        records.append({'path':rel,'bytes':len(data),'md5':md5,'status':status})
    print(table.name,'uploaded',len(files),'files',flush=True)
pathlib.Path('work/arvelis-upload-verification.json').write_text(json.dumps(records,indent=2))
