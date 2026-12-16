"""Azure Automation entry point. The deployment embeds the policy and fixed identifiers."""
import os
import sys
import base64
import urllib.request as net
from urllib.error import HTTPError
from urllib.parse import quote

class StopRedirect(net.HTTPRedirectHandler):
    def redirect_request(self,*args):return None

class AzurePilot:
    def __init__(self,settings):
        self.s=settings
        self.known=set(settings['known'])
        self.auth={}
        self.stage='startup'

    def identity(self,resource):
        if resource not in self.auth:
            endpoint=os.environ['IDENTITY_ENDPOINT']
            connector='&' if '?' in endpoint else '?'
            req=net.Request(endpoint+connector+urlencode(dict(resource=resource)),
                headers={'X-IDENTITY-HEADER':os.environ['IDENTITY_HEADER'],'Metadata':'true'})
            with net.build_opener(StopRedirect).open(req,timeout=25) as r:
                token=json.load(r)['access_token']
            claims=json.loads(base64.urlsafe_b64decode(token.split('.')[1]+'==='))
            require(claims['tid']==self.s['tenant'] and claims['oid']==self.s['identity'],'Wrong scheduled principal')
            self.auth[resource]=token
        return self.auth[resource]

    def read(self,resource,url,body=None):
        # Only retry idempotent reads. Never retry a submission or cancellation.
        if body is not None and resource==self.s['ai']:
            return self._fetch(resource,url,body)
        for attempt in range(3):
            try:
                return self._fetch(resource,url,body)
            except HTTPError as err:
                if attempt==2 or err.code not in (403,429,502,503,504):raise
                time.sleep(8*(attempt+1))

    def _fetch(self,resource,url,body=None):
        token=self.identity(resource)
        headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','ClientType':'NuveiCaldovaPilot'}
        if resource==self.s['ai']:
            headers['Foundry-Features']='MicrosoftCopilot=V1Preview,Skills=V1Preview'
        req=net.Request(url,None if body is None else json.dumps(body).encode(),headers)
        with net.build_opener(StopRedirect).open(req,timeout=42) as r:
            raw=r.read()
            return json.loads(raw) if raw else {}

    def ai(self,path,body=None):
        self.stage='Foundry '+('submit' if body else 'cancel' if body=={} else 'read')
        if body is not None:
            allowed_write(path,body)
        else:
            require(path==JOBS or re.fullmatch(JOBS+r'/opt_[a-f0-9]{32}',path),'Unsupported read')
        return self.read(self.s['ai'],self.s['endpoint']+path+'?api-version=v1',body)

    def arm(self,path,data=None):
        return self.read('https://management.azure.com/','https://management.azure.com'+path,data)

    def posted(self):
        self.stage='resource group cost'
        totals=[]
        for rg in self.s['groups']:
            body=dict(type='ActualCost',timeframe='MonthToDate',dataset=dict(granularity='None',
                aggregation=dict(totalCost=dict(name='Cost',function='Sum'))))
            p=self.arm(rg+'/providers/Microsoft.CostManagement/query?api-version=2025-03-01',body)['properties']
            require(not p.get('nextLink') and [v['name'] for v in p['columns']]==['Cost','Currency'],'Incomplete billing')
            (amount,currency),=p['rows']
            require(currency=='USD','Unknown currency')
            totals.append(dollars(amount))
        return totals

    def estimate(self):
        self.stage='model estimate'
        end=dt.datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        path=self.s['account']+'/providers/microsoft.insights/metrics?api-version=2023-10-01&metricnames=FoundryModelEstimatedCost&timespan=2026-12-13T00:00:00Z/'+end+'&interval=FULL&aggregation=Total'
        metric,=self.arm(path)['value']
        values=[dollars(row['total']) for s in metric['timeseries'] for row in s['data']]
        require(metric['name']['value']=='FoundryModelEstimatedCost' and sum(values)>0,'Missing model usage')
        return sum(values)

    def query(self,kql):
        self.stage='lab telemetry'
        host='https://api.loganalytics.io'
        kql=kql.replace('| where TimeGenerated',f"| where _ResourceId =~ '{self.s['component']}' and TimeGenerated")
        r=self.read(host,host+'/v1/workspaces/'+self.s['workspace']+'/query',dict(query=kql))
        require(not r.get('error') and len(r['tables'])==1,'Trace query incomplete')
        return r['tables'][0]['rows']

    def reserve(self,key):
        import automationassets
        self.stage='reserve'
        require(automationassets.get_automation_variable('NightlyReservation')=='unused','Review earlier submission')
        automationassets.set_automation_variable('NightlyReservation',key)
        require(automationassets.get_automation_variable('NightlyReservation')==key,'Reservation failed')

def main(settings):
    client=AzurePilot(settings)
    try:
        import automationassets
        client.stage='approval interlock'
        state=automationassets.get_automation_variable('NightlyReservation')
        require(isinstance(state,str) and (state=='unused' or state.startswith(LABEL)),'Invalid reservation')
        now=dt.datetime.now(UTC)
        # Only the linked schedule's UTC start window can launch an optimization.
        live=now.date()>START.date() and now<END and now.hour==0 and 10<=now.minute<=45
        cutoff=now.replace(hour=0,minute=0,second=0,microsecond=0) if live else now
        print(json.dumps(dict(mode='nightly' if live else 'read-only',at=now.isoformat(),reserved=state!='unused')),flush=True)
        result=tick(client,cutoff,live)
        print(json.dumps(result),flush=True)
    except Exception as error:
        safe={'stage':client.stage,'kind':type(error).__name__,'decision':'hold'}
        if isinstance(error,HTTPError):
            safe['code']=error.code
            try:
                details=json.load(error)['error']
                safe['reason']=str(details.get('code'))[:60]
                message=details['message']
                safe['actions']=re.findall(r'Microsoft\.[A-Za-z.]+/[A-Za-z0-9/_.-]+',message)[:3]
            except Exception:pass
        print(json.dumps(safe),flush=True)
        sys.exit(1)
