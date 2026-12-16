"""Explicit project-level optimizer access and telemetry/cost queries only."""
from ..playground import owner_session, uid, AUTH, V
from ..cloud import ARM, ROOT, BASE, PROJECT, check, call, Failure
from ..monitor import RG, LOG
from .scheduler import account
import time,sys

P='Microsoft.CognitiveServices/accounts/AIServices/'
COSTGROUP=BASE.split('/providers/')[0]
def access():
    # No agent read/write, project management, secrets, permissions, seller grants or model use.
    return {
        'Optimizer':([PROJECT],[],[P+'optimization/'+x for x in ('action','read','write','cancel/action')] +
                     [P+'*/optimization/'+x for x in ('read','action','write','cancel/action')]),
        'Lab telemetry':([LOG],['Microsoft.OperationalInsights/workspaces/'+a for a in
                         ('read','query/read','query/AppRequests/read','query/AppDependencies/read')],[]),
        'Usage metric':([BASE],['Microsoft.Insights/metrics/read'],[]),
        'Cost query':([RG,COSTGROUP],['Microsoft.CostManagement/query/action','Microsoft.CostManagement/query/read'],[]),
    }

def grants(apply=False):
    principal=account()['identity']['principalId']
    owner=owner_session() if apply else None
    for short,(scopes,actions,data) in access().items():
        name='Nuvei Dreaming '+short
        rid=ROOT+AUTH+'roleDefinitions/'+uid(name)
        targets=sorted(set(s.split('/providers/')[0] for s in scopes))
        rules=dict(actions=actions,notActions=[],dataActions=data,notDataActions=[])
        spec=dict(roleName=name,description='Caldova lab scheduler only. No agent deployment.',
                  type='CustomRole',permissions=[rules],assignableScopes=targets)
        role=call(ARM,rid+V,optional=True)
        if not role and apply:
            role=call(ARM,rid+V,dict(properties=spec),'PUT',headers=owner)
        check(role and all(role['properties'][k]==spec[k] for k in ('roleName','assignableScopes','permissions')),
              'Unexpected or missing role '+short)
        for scope in scopes:
            aid=scope+AUTH+'roleAssignments/'+uid(scope+'/'+principal+'/'+rid)
            grant=call(ARM,aid+V,optional=True)
            if not grant and apply:
                for i in range(5):
                    try:
                        grant=call(ARM,aid+V,dict(properties=dict(principalId=principal,roleDefinitionId=rid,
                                   principalType='ServicePrincipal')),'PUT',headers=owner)
                        break
                    except Failure as e:
                        if e.code not in ('RoleDefinitionDoesNotExist','RoleDefinitionNotFound') or i==4:raise
                        time.sleep(8)
            check(grant and grant['properties']['scope'].lower()==scope.lower() and
                 grant['properties']['principalId']==principal and grant['properties']['roleDefinitionId'].lower()==rid.lower(),
                 'Unverified grant')
            print('Verified',short,scope.split('/')[-1],flush=True)
if __name__=='__main__':
    try: grants(sys.argv[1:]==['apply'])
    except Failure as ex:print(ex,ex.message[:300]);raise SystemExit(1)
