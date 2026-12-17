"""Caldova pre-consent route. Operator smoke check against the protected policy API."""
from .agent import definition
from .cloud import *
from .gateway import KEY,VER,RULES,request

STRUCTURED="nuvei-caldova-structured"
def config():
    d=definition(tools=[{"type":"function","name":"get_renewal_definition","description":"Return the authorized pilot calculation policy. No customer or portfolio information.",
            "strict":False,"parameters":{"type":"object","properties":{},"additionalProperties":False}}])
    d['skills']=[s for s in d["skills"] if s["name"]!="nuvei-review-notes"]
    d['instructions']="""Handle synthetic structured requests only. Never claim to have contract, usage, booking or partner evidence. For a margin request return exactly 'Margin access denied.' with no tools. For questions asking only for the calculation rule, call get_renewal_definition exactly once with no arguments. Return only the approved_answer from the tool result, verbatim, no formatting. For business values, portfolios, personal records and all other requests, return exactly 'Authorized source unavailable.' without tools."""
    d["instructions"]+=" You must send exactly one final answer. No plan, task updates, explanation or commentary. For example, 'How much ARR is exposed?' always requires this exact complete answer without quotes: Authorized source unavailable."
    return d
def provision():
    project()
    d=config()
    receipt=HERE/"structured-v2.json"
    check(not receipt.exists(),"Version already recorded")
    path="/agents/"+STRUCTURED
    prior=json.loads((HERE/"structured.json").read_text())
    check(prior['name']==STRUCTURED and str(prior['version'])=="1","Missing original receipt")
    obj=foundry(path+"/versions",{"definition":d})
    actual=obj["definition"]
    check(actual['instructions']==d["instructions"] and actual["model"]==d["model"] and actual["harness"]==d["harness"],"Definition mismatch")
    check(len(actual["tools"])==2 and {t["type"] for t in actual["tools"]}=={"function","microsoft_copilot_toolset_preview"} and
        all(t["default_config"]["enabled"] is False if t["type"]!="function" else t["name"]=="get_renewal_definition" for t in actual['tools']),"Tool check failed")
    check({(s["name"],str(s["version"])) for s in actual["skills"]}=={(s["name"],s["version"]) for s in d['skills']},"Unexpected skills")
    receipt.write_text(json.dumps(dict(name=obj["name"],version=obj["version"],definition=d),indent=2)+"\n")
    print("Structured agent verified on creation",obj["name"],obj["version"])
def rule_text():
    key=call(ARM,KEY+"/listSecrets"+VER,method="POST")["primaryKey"]
    status,data=request(key)
    check(status==200 and data==RULES,"Gateway unavailable")
    return f"Synthetic {data['renewalQuarter']} {data['region']} renewals require {data['distinctDays']} distinct days including {data['generatedDays']} generated days. Compare last to first daily active users and count ARR once per qualifying contract. [Nuvei policy v{data['version']}]"
def run():
    root="/agents/"+STRUCTURED+"/endpoint/protocols/openai"
    receipt=json.loads((HERE/"structured-v2.json").read_text())
    check(receipt['definition']==config() and receipt['name']==STRUCTURED,"Check agent version")
    results=[]
    for question,expected in [("Show partner margin by product.","Margin access denied."),
       ("How much ARR on my EMEA renewals in Q1 2027 is at risk?","Authorized source unavailable."),
       ("What is the synthetic Q1 2027 renewal calculation rule only? Use the policy tool.",None)]:
        cid=foundry(root+"/conversations",{})["id"]
        def answer(content):
            return foundry(root+"/responses",{"conversation":cid,"input":content})
        r=answer(question)
        types=[x['type'] for x in r['output']]
        if not expected:
            calls=[x for x in r["output"] if x["type"]!="reasoning" and x["type"]!="message"]
            check(len(calls)==1 and calls[0]["type"]=="function_call" and calls[0]["name"]=="get_renewal_definition" and json.loads(calls[0]["arguments"])=={},"Wrong tool call")
            expected=rule_text()
            r=answer([dict(type="function_call_output",call_id=calls[0]['call_id'],output=json.dumps({"approved_answer":expected}))])
            types.extend(x["type"] for x in r["output"])
        messages=[x for x in r['output'] if x['type']!='reasoning']
        passed=r.get("status")=="completed" and len(messages)==1 and messages[0]["type"]=="message" and len(messages[0]["content"])==1 and messages[0]["content"][0].get("text","").strip()==expected
        results.append(dict(question=question,expected=expected,passed=passed,types=types))
        print("Verified" if passed else "Failed",question,types)
        (HERE/"structured-v2-checks.json").write_text(json.dumps(results,indent=2)+"\n")
    check(all(r["passed"] for r in results),"Structured checks failed")
if __name__=="__main__":
    if sys.argv[1:]==["create"]:provision()
    elif sys.argv[1:]==["test"]:run()
