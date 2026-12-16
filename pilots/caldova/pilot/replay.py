"""Render the two recorded answers offline, with the same controls and typography as Stage 1."""
import json
from .model import HERE
from .answer import answer

def build():
    snapshots=[]
    for k in 'AB':
        saved=json.loads((HERE/'evidence'/f'answer-{k}.json').read_text())
        offline=json.loads(json.dumps(answer(k)))
        if not all(saved[n]==v for n,v in offline.items() if n!='readMode'):
            raise ValueError('Live result differs from fixture')
        snapshots.append(saved)
    template=(HERE.parent/'page.html').read_text()
    shell=template.split('</style>')[0].replace('Renewal risk ·','Portfolio comparison ·')
    dialog=template[template.index('<dialog'):template.index('<script>')]
    page=(HERE/'compare.html').read_text().replace('<!--dialog-->',dialog)
    (HERE.parent/'Portfolio-Comparison.html').write_text(shell+page.replace('/*RESULTS*/',json.dumps(snapshots).replace('<',r'\u003c')))

if __name__=='__main__':
    build()
