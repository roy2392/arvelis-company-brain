"""Simulation-only MCP entry point. Persona fixed at process launch."""
from typing import Any
from argparse import ArgumentParser
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from .answer import answer


def serve(persona,live):
    server=FastMCP('Arvelis scoped simulation')

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True,openWorldHint=live))
    def my_emea_renewals() -> dict[str,Any]:
        """Simulate the current test persona's Q1 2027 renewal exposure.
        All data is synthetic, with 83 generated days and 7 Arvelis days.
        Cite source keys and never infer churn or real identity from these results.
        """
        result=answer(persona,live)
        for row in result.get('rows',[]):
            series=row.pop('active')
            row['firstUsers'],row['lastUsers']=series[0],series[-1]
        result.pop('dates',None)
        return result

    server.run(transport='stdio')


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--persona',choices=['A','B','X'],required=True)
    p.add_argument('--live',action='store_true')
    args=p.parse_args()
    serve(args.persona,args.live)
