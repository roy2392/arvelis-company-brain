"""Inspect existing lab traces. No telemetry settings are changed."""
from .experiment import LAB,check,json
from ..monitor import INS,ARM,call,token,http,NoRedirect
from urllib.parse import urlencode
from functools import lru_cache

@lru_cache(None)
def properties():
    return call(ARM,INS+'?api-version=2020-02-02')['properties']

def query(statement):
    host="https://api.applicationinsights.io"
    h={"Authorization":"Bearer "+token(host)}
    url=host+"/v1/apps/"+properties()['AppId']+'/query?'+urlencode({'query':statement})
    with http.build_opener(NoRedirect).open(http.Request(url,headers=h),timeout=45) as resp:
        body=json.load(resp)
        check(not body.get("error"),"Incomplete trace query")
        return body['tables'][0]['rows']

def inspect():
    return query("""union requests, dependencies
    | where timestamp > ago(2h)
    | extend d=customDimensions
    | where tostring(d["gen_ai.agent.name"]) == '"""+LAB+"""' or cloud_RoleName == '"""+LAB+"""'
    | summarize n=count(), inputs=countif(isnotempty(d['gen_ai.input.messages'])), outputs=countif(isnotempty(d['gen_ai.output.messages'])) by itemType, tostring(d['gen_ai.operation.name'])""")

if __name__=='__main__':print(inspect())
