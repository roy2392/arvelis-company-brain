"""Read-only Foundry inventory. Persist only verified asset names and versions."""
from .cloud import *
from caldova.agent import skills
from caldova.connection import TARGET
from caldova.structured import STRUCTURED
from caldova.agent import AGENT
from caldova.note_reader import READER,verify_agent
expected={AGENT:5,STRUCTURED:4,READER:1}
verified={}
for attempt in range(4):
 for route in ('agents','skills'):
  if route in verified:continue
  try:
   items=foundry('/'+route)['data']
   if route=='agents':
    evidence={}
    for a in items:
     key=a['name']
     if key not in expected: continue
     v=a["versions"]["latest"]
     d=v["definition"]
     check(str(v["version"])==("1" if key==READER else "2") and d['model']=="gpt-5" and d['harness']['type']=="microsoft_copilot_preview","version mismatch")
     check(len(d['skills'])==expected[key] and all(s['name'] in skills and str(s['version'])=="1" for s in d['skills']),"skills mismatch")
     tools={t['type']:t for t in d["tools"]}
     check(tools['microsoft_copilot_toolset_preview']['default_config']['enabled']==False,"Unexpected builtins")
     if key==AGENT:
      t=tools["mcp"]
      check(t['server_url']==TARGET and t["require_approval"]=="always" and t["allowed_tools"]["tool_names"]==["retrieve"],"Unexpected MCP")
     elif key==READER: verify_agent(v)
     else: check(tools["function"]["name"]=="get_renewal_definition","Unexpected tool")
     evidence[key]={"version":v['version'],"skills":[s['name'] for s in d['skills']],"tools":sorted(tools)}
    check(set(evidence)==set(expected),"Partial list")
    verified[route]=evidence
   else:
    check({x['name'] for x in items}==set(skills),"Partial skills")
    verified[route]=sorted(skills)
   print(route,verified[route],flush=True)
  except Failure as e: print("Readback",route,e)
 if len(verified)==2:break
 time.sleep(3)
check(len(verified)==2,"Incomplete Foundry response. Retry read-back only.")
if verified: (HERE/'readback.json').write_text(json.dumps(verified,indent=2)+"\n")
