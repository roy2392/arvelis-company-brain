from .discover import probe
from .agents import config,execute
def run(a):
    q=config(a)['instructions'].splitlines()[1]
    try:
        r=probe(a,'ask_ontology',{'request':q})
        print(a,r.get('isError'),str(r.get('content'))[:590])
    except Exception as e: print(a,type(e).__name__,str(e)[:175])
if __name__=='__main__':execute(run)
