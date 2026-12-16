"""Produce deployment commands for the simulation database only."""
import json
from .model import HERE, generate

SCHEMA='RecordKey:string, Kind:string, Version:long, Disposition:string, OwnerKey:string, Area:string, SourceSystem:string, TargetField:string, ExpiresOn:datetime'
FUNCTION=""" .create-or-alter function with (folder='SyntheticPilot', docstring='Simulation only. Never use a caller-selected persona as authorization.') PilotLookupSimulated(Persona:string) {
PilotMetadata
| summarize Versions=make_set(tostring(pack_array(Disposition,OwnerKey,Area,SourceSystem,TargetField,ExpiresOn)),2), take_any(*) by RecordKey, Kind, Version
| summarize arg_max(Version, *) by RecordKey, Kind
| where Persona in ('A','B') and array_length(Versions)==1 and Disposition=='active' and ExpiresOn>datetime(2026-11-04)
| where (Kind=='account' and OwnerKey==Persona and Area=='EMEA') or (Kind=='route' and OwnerKey=='Sales-EMEA')
| project RecordKey,Kind,SourceSystem,TargetField
}""".strip()


def events(data):
    for row in data['accounts']:
        yield (row['AccountId'],'account',1,'active',row['OwnerId'],row['Region'],'Salesforce','AccountId','2026-11-05')
    for row in data['routes']:
        yield (row['Term'],'route',1,'active',row['RequiredGroup'],'NA',row['TargetSystem'],
               row['TableName']+'.'+row['FieldName'],'2026-11-05')
    for state in ('revoked','partial','deleted','unresolved','expired','conflict'):
        k='probe-'+state
        # Newer restrictive state precedes the late, replayed older grant.
        yield (k,'account',2,'active' if state=='expired' else state,'A','EMEA','Salesforce','AccountId',
               '2026-11-03' if state=='expired' else '2026-11-05')
        yield (k,'account',2 if state=='conflict' else 1,'active','A','EMEA','Salesforce','AccountId','2026-11-05')
    yield ('acct-31','account',1,'active','A','EMEA','Salesforce','AccountId','2026-11-05')


if __name__=='__main__':
    lines=[','.join(map(str,event)) for event in events(generate())]
    (HERE/'index.kql').write_text(f'.create-merge table PilotMetadata ({SCHEMA})\n\n'+
        '.ingest inline into table PilotMetadata <|\n'+'\n'.join(lines)+'\n\n'+FUNCTION+'\n')
    print(len(lines),'metadata events')
