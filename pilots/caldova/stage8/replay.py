"""Build a standalone aggregate-only release review from saved evidence."""
import json
from .gate import HERE,load,digest,build_bundle,check_bundle,candidate
from stage6.cloud import guard


def build():
    data=load('stage8/report.json')
    base=build_bundle()
    check_bundle(base)
    guard(data['baselineHash']==data['restoredHash']==digest(base))
    guard(data['candidateHash']==digest(candidate(base)))
    guard(data['negativeControl']['decision']=='blocked' and not data['candidate']['release'])
    guard(all(not data[k]['failures'] for k in ('baseline','candidate','restored')))
    head=(HERE.parent/'stage6'/'template.html').read_text().split('</style>')[0]
    page=head.replace('Agent verification','Release review')+(HERE/'template.html').read_text()
    (HERE.parent/'Release-Review.html').write_text(page.replace('/*DATA*/',json.dumps(data).replace('<',r'\u003c')))


if __name__=='__main__':
    build()
