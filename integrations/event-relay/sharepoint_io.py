"""Graph delta ingestion and versioned file copies to a configured OneLake item."""
import hashlib
import os
import re
from urllib.parse import quote, urlsplit, urljoin

import requests

from cloud_io import credential, graph_token, safe_json

GRAPH = 'https://graph.microsoft.com'


def fetch_graph(path, params=None):
    return safe_json(urljoin(GRAPH, path), graph_token(), GRAPH, params)


def file_path(drive_id, item):
    version = hashlib.sha256(str(item.get('eTag', item.get('lastModifiedDateTime',''))).encode()).hexdigest()[:24]
    # Item IDs are data, never path instructions; file names are single encoded segments.
    segments = ['source-files','sharepoint',drive_id,item['id'],version,item.get('name','content')]
    if any(s in ('.','..') or '/' in s or '\\' in s for s in segments):
        raise ValueError('Invalid source file path segment')
    return '/'.join(quote(str(s), safe='') for s in segments)


def copy_to_onelake(drive_id, item):
    max_bytes = int(os.environ.get('SHAREPOINT_MAX_FILE_BYTES','52428800'))
    if int(item.get('size',0)) > max_bytes:
        raise ValueError('Source file exceeds configured ingestion limit; cursor not advanced')
    headers={'Authorization':'Bearer '+graph_token()}
    url=f'{GRAPH}/v1.0/drives/{quote(drive_id,safe="")}/items/{quote(item["id"],safe="")}/content'
    response=requests.get(url,headers=headers,timeout=(10,30),allow_redirects=False,stream=True)
    if response.status_code==302:
        target=response.headers['Location']; host=urlsplit(target).hostname or ''
        allowed_host=os.environ.get('SHAREPOINT_HOSTNAME','').lower()
        if not allowed_host or urlsplit(target).scheme!='https' or host.lower()!=allowed_host:
            response.close()
            raise ValueError('Download redirect is outside the configured SharePoint host')
        response.close()
        # Download URL is preauthenticated. Never forward the Graph bearer token.
        response=requests.get(target,timeout=(10,30),allow_redirects=False,stream=True)
    if response.status_code!=200:
        response.close()
        raise RuntimeError('SharePoint content download failed')
    content=bytearray()
    try:
        for chunk in response.iter_content(1024*1024):
            content.extend(chunk)
            if len(content)>max_bytes:raise ValueError('Source file exceeds configured ingestion limit')
    finally:response.close()
    # Verify version did not change while bytes were fetched; a subsequent retry gets the new version.
    current=fetch_graph(f'/v1.0/drives/{quote(drive_id,safe="")}/items/{quote(item["id"],safe="")}')
    if current.get('eTag')!=item.get('eTag'):
        raise RuntimeError('SharePoint file changed during download; retry delta page')
    ws=os.environ['ONELAKE_WORKSPACE_ID']; lh=os.environ['ONELAKE_LAKEHOUSE_ID']
    for value in (ws,lh):
        if not re.fullmatch(r'[0-9a-fA-F-]{36}',value):raise ValueError('Expected Fabric item UUID')
    path=file_path(drive_id,item)
    base=f'https://onelake.dfs.fabric.microsoft.com/{ws}/{lh}/Files/'
    auth={'Authorization':'Bearer '+credential().get_token('https://storage.azure.com/.default').token,
          'x-ms-version':'2023-11-03'}
    # Create directories idempotently; errors never include response bodies/credentials.
    pieces=path.split('/')
    for n in range(1,len(pieces)):
        r=requests.put(base+'/'.join(pieces[:n]),params={'resource':'directory'},headers=auth,
                       timeout=(10,30),allow_redirects=False)
        if r.status_code not in (201,409):raise RuntimeError('OneLake directory creation failed')
    target=base+path
    for method,params,data in [('PUT',{'resource':'file'},None),
            ('PATCH',{'action':'append','position':'0'},bytes(content)),
            ('PATCH',{'action':'flush','position':str(len(content))},None)]:
        r=requests.request(method,target,params=params,data=data,headers=auth,
                           timeout=(10,60),allow_redirects=False)
        if r.status_code not in (200,201,202):raise RuntimeError('OneLake content write failed')
    return {'path':f'Files/{path}','sha256':hashlib.sha256(content).hexdigest(),'bytes':len(content),
            'workspace_id':ws,'lakehouse_id':lh,'etag':item.get('eTag')}


def renew_subscription(subscription_id, expiration):
    return safe_json(f'{GRAPH}/v1.0/subscriptions/{quote(subscription_id,safe="")}', graph_token(), GRAPH,
                     method='PATCH',body={'expirationDateTime':expiration})
