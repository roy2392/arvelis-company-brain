"""Project scoped agent invocation for the approved demo users only."""
from .cloud import *
from .identity import identities,ALIASES
import uuid
ROLE=ROOT+"/providers/Microsoft.Authorization/roleDefinitions/eed3b665-ab3a-47b6-8f48-c9382fb1dad6"
SCOPE=PROJECT+"/providers/Microsoft.Authorization/roleAssignments/"
def assign(create=False):
    project()
    _,users=identities()
    for name,oid in zip(ALIASES,users):
        path=SCOPE+str(uuid.uuid5(uuid.NAMESPACE_URL,PROJECT+"/"+oid+"/"+ROLE))+"?api-version=2022-04-01"
        a=call(ARM,path,optional=True)
        if not a and create:
            call(ARM,path,{"properties":{"principalId":oid,"principalType":"User","roleDefinitionId":ROLE}},"PUT")
            a=call(ARM,path)
        check(a and a["properties"]["scope"].lower()==PROJECT.lower() and a['properties']['principalId']==oid and
           a["properties"]["roleDefinitionId"].lower()==ROLE.lower(),"Unexpected scope or role")
        print("Agent Consumer verified",name)
if __name__=="__main__":assign(sys.argv[1:]==["apply"])
