"""Only package the reviewed synthetic fixtures in the public-facing offline page."""
from pathlib import Path
import json
from .review import review

HERE=Path(__file__).resolve().parent


def build():
    data=json.loads((HERE/'results.json').read_text())
    if (data['review']!=dict(review('A'),readMode='Fabric operator read') or data['control']!=review('B')
            or data['margin']!=['denied','denied'] or data['renewals']!=[114000,42000]):
        raise ValueError('Unverified capture')
    payload={k:data[k] for k in ('review','control','margin','renewals')}
    html=(HERE/'review.html').read_text().replace('/*DATA*/',json.dumps(payload).replace('<',r'\u003c'))
    (HERE.parent/'Sales-Review.html').write_text(html)


if __name__=='__main__':
    build()
