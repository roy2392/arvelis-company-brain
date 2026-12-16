"""Read only grant metadata for the named managed-tenant pilot candidates."""
import json
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from pilot.fabric import token

WORK_IQ='fdcc1f02-fc51-4226-8753-f668596af7f7'


def get(collection,where,fields):
    url='https://graph.microsoft.com/v1.0/'+collection+'?'+urlencode({'$filter':where,'$select':fields})
    with urlopen(Request(url,headers={'Authorization':'Bearer '+token('https://graph.microsoft.com')}),timeout=25) as resp:
        data=json.load(resp)
    if '@odata.nextLink' in data:
        raise ValueError('Incomplete metadata')
    return data['value']


def inspect():
    work,=get('servicePrincipals',f"appId eq '{WORK_IQ}'",'id,accountEnabled,oauth2PermissionScopes')
    clients=[]
    for app in get('servicePrincipals',"startsWith(displayName,'arvelis')",'id,displayName'):
        grants=get('oauth2PermissionGrants',f"clientId eq '{app['id']}'",'resourceId,scope')
        scopes={s for g in grants if g['resourceId']==work['id'] for s in g['scope'].split()}
        clients.append(dict(client=app['displayName'],delegatedScopes=sorted(scopes)))
    return dict(checkedAt=datetime.now(timezone.utc).isoformat(),workIQPrincipalEnabled=work['accountEnabled'],
                askScopeListed=any(s['value']=='WorkIQAgent.Ask' and s['isEnabled'] for s in work['oauth2PermissionScopes']),
                clients=clients,contentRetrieval='disabled',tenantPolicy='unverified',billing='unverified')


if __name__=='__main__':
    result=inspect()
    Path(__file__).with_name('readiness.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
