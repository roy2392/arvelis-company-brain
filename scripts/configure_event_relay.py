"""Register authorized source endpoints without exporting their credentials.

GitHub first-time setup provisions the signing secret through the Key Vault ARM
API, so a private-only vault need not be opened to the operator's laptop.
Existing matching hooks are reused; this command never silently rotates keys.
"""
from __future__ import annotations
import argparse
import json
import re
import secrets
import subprocess
import urllib.error
import urllib.request


def az_token(resource):
    p=subprocess.run(['az','account','get-access-token','--resource',resource,'-o','json'],
                     capture_output=True,text=True,check=True)
    return json.loads(p.stdout)['accessToken']


def arm(path,method='GET',body=None):
    req=urllib.request.Request('https://management.azure.com'+path,method=method,
        headers={'Authorization':'Bearer '+az_token('https://management.azure.com/'),'Content-Type':'application/json'},
        data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req,timeout=60) as r:
            raw=r.read();return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'Azure operation failed with HTTP {e.code}; response suppressed') from None


def github_api(path,method='GET',body=None):
    command=['gh','api',path,'-X',method]
    if body is not None:command+=['--input','-']
    p=subprocess.run(command,input=json.dumps(body) if body is not None else None,capture_output=True,text=True)
    if p.returncode:raise RuntimeError('GitHub operation failed; response suppressed')
    return json.loads(p.stdout) if p.stdout.strip() else {}


def configure_github(args):
    require_ready(args.function_app)
    root=f'repos/{args.repository}/hooks'
    url=f'https://{args.function_app}.azurewebsites.net/api/github'
    hooks=github_api(root)
    matches=[h for h in hooks if h.get('config',{}).get('url')==url]
    if len(matches)>1:raise RuntimeError('Ambiguous existing relay hooks')
    if matches:
        h=matches[0]
        if not set(['push','pull_request','issues']).issubset(h.get('events',[])):
            raise RuntimeError('Existing hook requires an explicit configuration repair')
        if not h.get('active'):
            h=github_api(root+'/'+str(h['id']),'PATCH',{'active':True})
        return {'id':h['id'],'active':h['active'],'events':h['events'],'reused':True}
    value=secrets.token_urlsafe(48)
    arm(args.resource_root+f'/providers/Microsoft.KeyVault/vaults/{args.key_vault}/secrets/github-webhook-secret?api-version=2023-07-01',
        'PUT',{'properties':{'value':value,'contentType':'GitHub webhook HMAC-SHA256'}})
    h=github_api(root,'POST',{'name':'web','active':True,'events':['push','pull_request','issues'],
        'config':{'url':url,'content_type':'json','insecure_ssl':'0','secret':value}})
    return {'id':h['id'],'active':h['active'],'events':h['events'],'reused':False}


def configure_monitor(args):
    require_ready(args.function_app)
    app_id=args.resource_root+'/providers/Microsoft.Web/sites/'+args.function_app
    keys=arm(app_id+'/functions/azure_monitor/listkeys?api-version=2024-04-01','POST',{})
    if not keys.get('default'):raise RuntimeError('Function key unavailable; deploy/index functions first')
    group_id=args.resource_root+'/providers/Microsoft.Insights/actionGroups/arvelis-brain-events'
    body={'location':'global','properties':{'groupShortName':'BrainEvents','enabled':True,
        'azureFunctionReceivers':[{'name':'BrainEventRelay','functionAppResourceId':app_id,
            'functionName':'azure_monitor','httpTriggerUrl':f'https://{args.function_app}.azurewebsites.net/api/azure-monitor?code='+keys['default'],
            'useCommonAlertSchema':True}]}}
    arm(group_id+'?api-version=2023-01-01','PUT',body)
    return {'action_group_id':group_id,'receiver':'BrainEventRelay','common_alert_schema':True}


def require_ready(function_app):
    """Do not register a producer against an app whose code is not running."""
    with urllib.request.urlopen(f'https://{function_app}.azurewebsites.net/api/health',timeout=20) as response:
        result=json.load(response)
    if result.get('status')!='ok' or result.get('schema')!='brain-event/v1':
        raise RuntimeError('Relay deployment has not passed its readiness probe')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',choices=['github','azure-monitor'])
    parser.add_argument('--subscription',required=True)
    parser.add_argument('--resource-group',required=True)
    parser.add_argument('--function-app',required=True)
    parser.add_argument('--key-vault')
    parser.add_argument('--repository')
    args=parser.parse_args(argv)
    for value in [args.subscription,args.resource_group,args.function_app]+([args.key_vault] if args.key_vault else []):
        if not re.fullmatch(r'[A-Za-z0-9_.-]+',value):parser.error('Invalid resource name')
    if args.source=='github' and (not args.key_vault or not args.repository):
        parser.error('GitHub requires --key-vault and --repository')
    if args.repository and not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',args.repository):parser.error('Invalid repository')
    args.resource_root=f'/subscriptions/{args.subscription}/resourceGroups/{args.resource_group}'
    result=configure_github(args) if args.source=='github' else configure_monitor(args)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    try:main()
    except Exception as error:
        # SDK/HTTP exception bodies can include credentials. Emit a bounded failure class.
        raise SystemExit('Source configuration failed: '+type(error).__name__) from None
