"""Stage 7 fixture tools. Existing gateway profiles keep their original tool list."""
from typing import Any
from mcp.types import ToolAnnotations
from stage5.gateway import Gateway,TOOLS,CURRENT
from stage5.review import review
from stage5.evidence import retrieve_example
from .partner import Partner,TEST_POLICY


class AcceptanceGateway(Gateway):
    catalog=TOOLS+('acme_h2','acme_p1')

    def __init__(self,live=False):
        super().__init__(live)
        self.partner=Partner(live)
        self.revoked_refs=set()
        self.search_count=0
        annotation=ToolAnnotations(readOnlyHint=True,openWorldHint=live)

        @self.server.tool(annotations=annotation)
        async def acme_h2() -> dict[str,Any]:
            """Return the authorized synthetic Acme H2 deals with the margin decision."""
            return await self.run('acme_h2')

        @self.server.tool(annotations=annotation)
        async def acme_p1() -> dict[str,Any]:
            """Replay the synthetic P1 policy against the same ticket's reauthorized scope."""
            return await self.run('acme_p1')

    def references(self,request):
        self.search_count+=1
        return [r for r in retrieve_example(request) if r.ref not in self.revoked_refs]

    def execute(self,tool,persona):
        if tool=='acme_h2':
            return self.partner.start(CURRENT.get(),persona)
        if tool=='acme_p1':
            return self.partner.follow(CURRENT.get(),persona,TEST_POLICY)
        if tool=='q3_sales_review':
            return review(persona,self.live,self.references)
        return super().execute(tool,persona)
