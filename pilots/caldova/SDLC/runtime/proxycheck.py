"""Check gateway deployment or refresh an approved policy without changing access."""
from .gateway import RULE,VER,ARM,call,check,policy,subjects,ALIASES,GATEWAY,Request,build_opener,NoRedirect,HTTPError
from .oauth import lookup,graph,scopes,MICRO,verify_connection
from caldova.cloud import Failure
from concurrent.futures import ThreadPoolExecutor
import sys,json

def client(a):
    app=lookup('applications','displayName','Caldova Checkout MCP - '+a)
    sp=lookup('servicePrincipals','appId',app['appId'])
    principal=subjects()[ALIASES.index(a)]
    path='servicePrincipals/'+sp['id']
    grant,=graph(path+'/oauth2PermissionGrants')['value']
    role,=graph(path+'/appRoleAssignedTo')['value']
    check(grant['principalId']==principal==role['principalId'] and grant['consentType']=='Principal' and sp['appRoleAssignmentRequired'] and set(grant['scope'].split())==set(scopes(a)),'Unexpected access')
    check(app['web']['redirectUris']==[verify_connection(a)],'Unexpected callback')
    print(a,'Principal only',grant['scope'],flush=True)
    return app['appId']

def refresh(mode):
    with ThreadPoolExecutor(2) as pool:clients=dict(zip(ALIASES,pool.map(client,ALIASES)))
    path=RULE+VER+'&format=rawxml'
    old=call(ARM,path)['properties']['value']
    check(all(c in old for c in clients.values()) and all(s in old for s in subjects()),'Unexpected route')
    from .fragments import ensure_fragments
    ensure_fragments(mode in ("diagnose","apply"))
    xml=policy(clients)
    if mode=='diagnose':
        xml=xml.replace('code="403" reason="Request denied"','code="412" reason="Request denied"').replace('code="403" reason="Outside release review"','code="422" reason="Outside release review"')
        xml=xml.replace('<on-error><return-response>',"""<on-error><choose><when condition='@(context.LastError.Source=="validate-azure-ad-token")'><return-response><set-status code="417" reason="Authentication required" /></return-response></when></choose><return-response>""")
    if mode in ('diagnose','apply'):
        call(ARM,RULE+VER,{'properties':{'format':'rawxml','value':xml}},'PUT',headers={'If-Match':'*'})
    current=call(ARM,path)['properties']['value']
    print('Read back',all(c in current for c in clients.values()),'diagnostic codes', '417' in current)
    try:
        with build_opener(NoRedirect).open(Request(GATEWAY,b'{"jsonrpc":"2.0","method":"tools/list","id":1}',{'Content-Type':'application/json'}),timeout=35):
            raise RuntimeError('Anonymous request succeeded')
    except HTTPError as e:print('Anonymous',e.code)
if __name__=='__main__':
    try:refresh(sys.argv[1])
    except Failure as e:print(e.status,e.code,e.message[:100]);sys.exit(1)
