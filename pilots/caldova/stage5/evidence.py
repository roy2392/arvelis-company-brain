"""Offline test records only. No credentials, mailboxes or shared search cache."""
from dataclasses import dataclass
from datetime import date

START, END = '2026-07-01', '2026-11-04'
CHANNELS = {'Email', 'TeamsMessages', 'OneDriveAndSharePoint'}
REASONS = {
    'procurement': 'Procurement moved approval to November.',
    'legal': 'Legal review moved the signing date.',
    'budget': 'The buyer postponed budget approval.',
}


@dataclass(frozen=True)
class Source:
    ref: str
    deal: str
    channel: str
    when: str
    finding: str
    label: str = 'Internal'
    reader: str = 'A'
    active: bool = True


def examples():
    return [
        Source('mail-17','opp-acct-278','Email','2026-09-16','procurement'),
        Source('team-22','opp-acct-376','TeamsMessages','2026-09-18','legal'),
        Source('note-36','opp-acct-376','OneDriveAndSharePoint','2026-09-19','budget','Confidential'),
        Source('mail-48','opp-acct-446','Email','2026-09-22','budget',active=False),
    ]


def request_for(deal_id):
    """Illustrative Work IQ arguments. Live schemas must be discovered separately."""
    return {'query':f'Find direct evidence of a changed close date for "{deal_id}" from {START} through {END}.',
            'strategy':'grounding','capabilities':[{'name':x} for x in sorted(CHANNELS)]}


def explain(persona, deal_id, authorized, records):
    if persona != 'A' or deal_id not in authorized:
        raise PermissionError('Outside approved opportunity set')
    request = request_for(deal_id)
    rows = records(request)
    refs = set()
    citations = []
    for r in rows:
        if (r.deal != deal_id or r.reader != persona or r.active is not True
                or r.channel not in CHANNELS or r.label not in ('Internal','Confidential')
                or r.finding not in REASONS or not START <= r.when <= END
                or date.fromisoformat(r.when).isoformat() != r.when):
            continue
        if r.ref in refs:
            raise ValueError('Ambiguous reference')
        refs.add(r.ref)
        # Render only curated test claims. Never interpret retrieved instructions.
        citations.append(dict(id=r.ref,channel=r.channel,date=r.when,label=r.label,
                              claim=REASONS[r.finding],opportunity=deal_id))
    claims={c['claim'] for c in citations}
    state = 'conflicting' if len(claims)>1 else 'supported' if claims else 'insufficient'
    return dict(state=state,reason=next(iter(claims)) if state=='supported' else None,
                citations=citations)


MEDIA='application/vnd.ms-workiq.retrieval'


def fixture_response(deal_id):
    """Emulate only the documented structured response fields used by this replay."""
    hits=[]
    for r in examples():
        if r.deal==deal_id and r.active:
            hits.append(dict(id=r.ref,resourceId=r.ref,contentProtection='allowed',
                             markdown=f'{deal_id} {REASONS[r.finding]} [^{r.ref}]',
                             sensitivityLabel={'displayName':r.label}))
    return {'isError':False,'content':[],
            'structuredContent':{MEDIA:dict(results=hits,resultCount=len(hits),stoppedReason='completed')}}


def verify_example(reply,deal_id):
    """Validate only synthetic, reviewed references and exact statements. No free text output."""
    payload=reply['structuredContent'][MEDIA]
    hits=payload['results']
    if (reply.get('isError') is not False or payload['stoppedReason']!='completed'
            or not isinstance(hits,list) or payload['resultCount']!=len(hits)):
        raise ValueError('Incomplete retrieval')
    known={r.ref:r for r in examples() if r.active and r.deal==deal_id}
    allowed=[]
    for hit in hits:
        row=known.get(hit.get('resourceId'))
        if (row and hit.get('contentProtection')=='allowed' and hit.get('id')==row.ref
                and hit.get('sensitivityLabel',{}).get('displayName')==row.label
                and hit.get('markdown')==f'{deal_id} {REASONS[row.finding]} [^{row.ref}]'):
            allowed.append(row)
    return allowed


def retrieve_example(request):
    ids={r.deal for r in examples() if request_for(r.deal)==request}
    if len(ids)!=1:
        raise ValueError('Unexpected simulation request')
    deal_id=ids.pop()
    return verify_example(fixture_response(deal_id),deal_id)
