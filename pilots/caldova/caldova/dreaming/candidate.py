"""Retrieve the exact candidate from the one recorded optimization job."""
from .watch import get,STATE,JOBS,foundry,check,json
from .experiment import SKILL

def candidate():
    j=get()
    ids={ref['candidate_id'] for act in j['activity_progress']['activities']
         for ref in act.get('references',[]) if ref.get('key')=='skill_candidate'}
    key,=ids
    c=foundry(JOBS+'/'+j['id']+'/candidates/'+key)
    check(c['job_id']==j['id'] and c['candidate_id']==key,'Candidate mismatch')
    (STATE/'candidate.json').write_text(json.dumps(c,indent=2))
    return j,c

if __name__=='__main__':
    j,c=candidate()
    print(j['status'],c['status'])
    for key in ('execution_summary','output','resolved_context'):
        print(key,list(c[key]) if isinstance(c.get(key),dict) else type(c.get(key)))
    print(str(c['execution_summary'])[:530],str(c['output'])[:450])

def skill_text(version):
    """Inspect the generated file without extracting the archive to disk."""
    from ..cloud import http, NoRedirect, token, AI, ENDPOINT
    from zipfile import ZipFile
    from io import BytesIO
    import re
    check(re.fullmatch(r'[1-9][0-9]*',version),'Invalid version')
    req=http.Request(ENDPOINT+'/skills/'+SKILL+'/versions/'+version+'/content?api-version=v1',
        headers={'Authorization':'Bearer '+token(AI),'Foundry-Features':'Skills=V1Preview','Accept':'application/zip'})
    with http.build_opener(NoRedirect).open(req,timeout=40) as resp:
        data=resp.read(1024*1024)
    with ZipFile(BytesIO(data)) as z:
        docs=[x for x in z.infolist() if not x.is_dir()]
        print('Files',[(x.filename,x.file_size) for x in docs])
        check(len(docs)==1 and docs[0].filename.split('/')[-1]=='SKILL.md' and docs[0].file_size<60000,'Review skill files before any test')
        return z.read(docs[0]).decode()
