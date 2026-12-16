"""Reproduce the saved query path by joining only synthetic identifiers."""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
FIELDS={'customer_accounts':['AccountId','AccountName'],'support_cases':['CaseId','AccountId'],
        'case_issues':['CaseId','IssueKey'],'jira_issues':['IssueKey'],
        'pull_requests':['PullRequestId','JiraIssueKey'],'commits':['PullRequestId','JiraIssueKey','Sha']}


def signature(rows):
    records=sorted(tuple(map(str,row)) for row in rows)
    if not records or len(records)!=len(set(records)):
        raise ValueError('Missing or duplicated path')
    return {'paths':len(records),'sha256':hashlib.sha256(json.dumps(records).encode()).hexdigest()}


def walk(graph):
    rows=[]
    for a,s in graph['account_case']:
        for case,i in graph['case_issue']:
            if case!=s:
                continue
            for issue,p in graph['issue_pr']:
                if issue!=i:
                    continue
                rows.extend((a,s,i,p,m) for pr,m in graph['pr_commit'] if pr==p)
    return rows


def extract(root):
    import pyarrow.parquet as pq
    def read(k):
        part,=(root/k).glob('*.parquet')
        return pq.ParquetFile(part).read(columns=FIELDS[k]).to_pylist()
    a,=[x['AccountId'] for x in read('customer_accounts') if x['AccountName']=='Lilac Capital']
    cases={x['CaseId'] for x in read('support_cases') if x['AccountId']==a}
    issues={x['IssueKey'] for x in read('jira_issues')}
    links=[(x['CaseId'],x['IssueKey']) for x in read('case_issues') if x['CaseId'] in cases and x['IssueKey'] in issues]
    keys={k for _,k in links}
    prs=[(x['JiraIssueKey'],x['PullRequestId']) for x in read('pull_requests') if x['JiraIssueKey'] in keys]
    commits=[(x['PullRequestId'],x['Sha']) for x in read('commits') if (x['JiraIssueKey'],x['PullRequestId']) in prs]
    return dict(account_case=sorted({(a,s) for s,_ in links}),case_issue=links,issue_pr=prs,pr_commit=commits)


if __name__=='__main__':
    root=HERE.parents[1]/'fabric-company-brain'/'arvelis-company-brain'/'data'/'engineering'
    graph=extract(root)
    print(signature(walk(graph)))
    (HERE/'engineering.json').write_text(json.dumps(graph,indent=2)+'\n')
