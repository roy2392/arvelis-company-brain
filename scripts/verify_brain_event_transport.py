"""Send three labeled synthetic Custom Endpoint events and verify latest-state replay.

Connection credentials are fetched in memory from Fabric, never saved or printed.
This is a transport test, not proof of a connected business source or consumer ACL.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import time
import uuid
from urllib.parse import urlsplit

import requests
from azure.identity import AzureCliCredential
from azure.eventhub import EventHubProducerClient, EventData


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True)
    parser.add_argument('--eventstream-id',required=True)
    parser.add_argument('--source-id',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    cfg=json.loads(Path(args.config).read_text());db=cfg['eventhouse_database']
    for value in (cfg['workspace_id'],args.eventstream_id,args.source_id,db['id']):uuid.UUID(value)
    host=db['properties']['queryServiceUri'].rstrip('/')
    if urlsplit(host).scheme!='https' or not urlsplit(host).hostname.endswith('.kusto.fabric.microsoft.com'):
        raise ValueError('Invalid Fabric KQL endpoint')
    credential=AzureCliCredential()
    fabric_token=credential.get_token('https://api.fabric.microsoft.com/.default').token
    url=f'https://api.fabric.microsoft.com/v1/workspaces/{cfg["workspace_id"]}/eventstreams/{args.eventstream_id}/sources/{args.source_id}/connection'
    r=requests.get(url,headers={'Authorization':'Bearer '+fabric_token,'x-ms-fabric-skill':'eventstream-cli'},timeout=30)
    if r.status_code!=200:raise RuntimeError('Fabric source connection lookup failed')
    connection=r.json()
    key=connection['accessKeys']['primaryConnectionString']
    run=str(uuid.uuid4());entity='synthetic-backbone-check/'+run
    now=dt.datetime.now(dt.timezone.utc)
    base={'source':'github','entity_type':'pull_request','entity_id':entity,'operation':'updated',
          'actor':'synthetic-transport-check','title':'SYNTHETIC backbone replay check',
          'acl':{'resolved':False,'users':[],'groups':[],'visibility':'restricted'},'schema_version':'brain-event/v1'}
    def event(version):
        return {**base,'occurred_at':(now-dt.timedelta(seconds=2-version)).isoformat(),
                'payload':{'simulation':True,'event_id':run+'-'+str(version),'version':version}}
    started=time.monotonic()
    with EventHubProducerClient.from_connection_string(key,eventhub_name=connection['eventHubName'],
            retry_total=1,auth_timeout=15) as producer:
        batch=producer.create_batch()
        for item in (event(2),event(1),event(2)):batch.add(EventData(json.dumps(item)))
        producer.send_batch(batch)
    kql_token=credential.get_token('https://kusto.kusto.windows.net/.default').token
    query=f'''let E={json.dumps(entity)};
print raw_rows=toscalar(BrainEvents | where entity_id==E | count),
      unique_events=toscalar(BrainEvents | where entity_id==E | summarize dcount(tostring(payload.event_id))),
      latest_rows=toscalar(BrainEntityLatest() | where entity_id==E | count),
      latest_version=toscalar(BrainEntityLatest() | where entity_id==E | project toint(payload.version))'''
    result=None
    while time.monotonic()-started<120:
        r=requests.post(host+'/v1/rest/query',headers={'Authorization':'Bearer '+kql_token},
                        json={'db':db['displayName'],'csl':query},timeout=30)
        if r.status_code!=200:raise RuntimeError('KQL verification query failed')
        table=r.json()['Tables'][0]
        result=dict(zip([c['ColumnName'] for c in table['Columns']],table['Rows'][0]))
        if result=={'raw_rows':3,'unique_events':2,'latest_rows':1,'latest_version':2}:break
        time.sleep(5)
    passed=result=={'raw_rows':3,'unique_events':2,'latest_rows':1,'latest_version':2}
    receipt={'verified_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
        'workspace_id':cfg['workspace_id'],'eventstream_id':args.eventstream_id,'source_id':args.source_id,
        'transport':'Eventstream CustomEndpoint','entity_id':entity,'passed':passed,
        'send_to_query_result_seconds':round(time.monotonic()-started,3),'result':result,
        'limitations':'Three synthetic events only; operator identity; no real source or consumer authorization proof.'}
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt,indent=2))
    if not passed:raise RuntimeError('Transport check did not pass within 120 seconds')


if __name__=='__main__':
    try:main()
    except Exception as error:raise SystemExit('Transport verification failed: '+type(error).__name__) from None
