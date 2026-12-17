"""Record paired live results only after checking both against the offline fixture."""
from .answer import answer
from .model import HERE
from .semantic import check_model
import json


def refresh():
    model = check_model()
    results = {}
    for persona in 'AB':
        actual = answer(persona,live=True)
        fixture = answer(persona)
        if actual['status'] != 'synthetic' or actual['definitionHash'] != model['sha256']:
            raise RuntimeError('Live answer missing or invalid')
        if any(actual[k]!=v for k,v in fixture.items() if k!='readMode'):
            raise RuntimeError('Fixture and live result differ')
        results[persona] = actual
    for persona, result in results.items():
        (HERE/'evidence'/f'answer-{persona}.json').write_text(json.dumps(result,indent=2))
        print(result['persona'], result['count'], result['exposed'], result['definitionHash'])


if __name__=='__main__':
    refresh()
