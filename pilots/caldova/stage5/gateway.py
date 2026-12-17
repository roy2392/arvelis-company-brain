"""Local Streamable HTTP MCP. Opaque, ephemeral simulation tickets stay in process."""
import asyncio
import json
import logging
import secrets
import time
from collections import deque
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from starlette.responses import Response
from pilot.answer import answer
from .review import review

AUDIENCE='local-pilot-mcp'
MAX_BODY=4096
TOOLS=('my_emea_renewals','q3_sales_review','restricted_margin')
CURRENT=ContextVar('simulation')
logging.getLogger('mcp').setLevel(logging.CRITICAL)


@dataclass(frozen=True)
class Ticket:
    persona: str
    audience: str
    expiry: float


class Gateway:
    catalog=TOOLS
    def __init__(self,live=False,limit=30,timeout=90):
        self.live=live
        self.limit=limit
        self.timeout=timeout
        self.tickets={}
        self.usage={p:deque() for p in 'AB'}
        self.audit=deque(maxlen=100)
        self.busy=set()
        server=FastMCP('Arvelis pilot',stateless_http=True,json_response=True,
                       max_request_body_size=MAX_BODY,log_level='ERROR')
        readonly=ToolAnnotations(readOnlyHint=True,openWorldHint=live)

        @server.tool(annotations=readonly)
        async def my_emea_renewals() -> dict[str,Any]:
            """Read simulated EMEA renewal exposure for the assigned test portfolio."""
            return await self.run(TOOLS[0])

        @server.tool(annotations=readonly)
        async def q3_sales_review() -> dict[str,Any]:
            """Compare simulated Q3 2026 bookings and targets. Explain Q4 slippage using test evidence only."""
            return await self.run(TOOLS[1])

        @server.tool(annotations=ToolAnnotations(readOnlyHint=True,openWorldHint=False))
        async def restricted_margin() -> dict[str,Any]:
            """Test the margin denial policy. Neither test user has margin access."""
            return await self.run(TOOLS[2])

        self.server=server
        self.app=server.streamable_http_app()

    def issue(self,persona,ttl=600,audience=AUDIENCE):
        if persona not in self.usage:
            raise ValueError('Unknown simulation')
        key=secrets.token_urlsafe(32)
        self.tickets[key]=Ticket(persona,audience,time.monotonic()+ttl)
        return key

    def valid(self,key):
        ticket=self.tickets.get(key)
        return ticket and ticket.expiry>time.monotonic() and ticket.audience==AUDIENCE

    def execute(self,tool,persona):
        if tool==TOOLS[0]:
            result=answer(persona,self.live)
            for row in result.get('rows',[]):
                series=row.pop('active')
                row['firstUsers'],row['lastUsers']=series[0],series[-1]
            result.pop('dates',None)
            return result
        if tool==TOOLS[1]:
            return review(persona,self.live)
        return {'status':'denied','simulation':True}

    async def run(self,tool):
        key=CURRENT.get()
        ticket=self.tickets[key]
        persona=ticket.persona
        start=time.monotonic()
        result={'status':'withheld','simulation':True}
        if self.valid(key) and persona not in self.busy:
            self.busy.add(persona)
            task=asyncio.create_task(asyncio.to_thread(self.execute,tool,persona))
            def cleanup(future):
                self.busy.discard(persona)
                if not future.cancelled():
                    future.exception()
            task.add_done_callback(cleanup)
            try:
                value=await asyncio.wait_for(asyncio.shield(task),timeout=self.timeout)
                if self.valid(key) and self.tickets[key]==ticket:
                    result=value
            except asyncio.TimeoutError:
                result['reason']='timeout'
            except Exception:
                result['reason']='verification failed'
        self.audit.append(dict(operation=tool,decision=result['status'],
                               elapsedMs=round(1000*(time.monotonic()-start))))
        return result

    async def __call__(self,scope,receive,send):
        if scope['type']=='lifespan':
            return await self.app(scope,receive,send)
        if scope['type']!='http':
            return
        async def reject(status):
            self.audit.append(dict(operation='request',decision=status))
            headers={'Retry-After':'60'} if status==429 else {}
            return await Response(status_code=status,headers=headers)(scope,receive,send)
        headers=scope['headers']
        auth=[v for k,v in headers if k==b'authorization']
        if scope['path']!='/mcp' or scope['query_string'] or b'origin' in dict(headers):
            return await reject(403)
        if len(auth)!=1 or not auth[0].startswith(b'Bearer '):
            return await reject(401)
        key=auth[0][7:].decode('latin1')
        if not self.valid(key):
            return await reject(401)
        if scope['method']!='POST':
            return await reject(405)
        history=self.usage[self.tickets[key].persona]
        now=time.monotonic()
        while history and now-history[0]>=60:
            history.popleft()
        if len(history)>=self.limit:
            return await reject(429)
        history.append(now)
        raw=bytearray()
        while True:
            message=await receive()
            if message['type']=='http.disconnect':
                return
            raw.extend(message['body'])
            if len(raw)>MAX_BODY:
                return await reject(413)
            if not message.get('more_body'):
                break
        try:
            obj=json.loads(raw.decode('utf8'))
            method=obj['method']
            if method not in ('initialize','notifications/initialized','ping','tools/list','tools/call'):
                return await reject(403)
            if method=='tools/call':
                params=obj['params']
                if (params['name'] not in self.catalog or params.get('arguments',{})!={}
                        or set(params)-{'arguments','name'}):
                    return await reject(400)
        except (ValueError,KeyError,TypeError,RecursionError):
            return await reject(400)
        async def replay():
            if raw:
                body=bytes(raw)
                raw.clear()
                return dict(type='http.request',body=body,more_body=False)
            return await receive()
        ctx=CURRENT.set(key)
        try:
            await self.app(scope,replay,send)
        finally:
            CURRENT.reset(ctx)


if __name__=='__main__':
    from argparse import ArgumentParser
    parser=ArgumentParser(description='Local synthetic pilot over MCP stdio')
    parser.add_argument('--persona',required=True,choices=['A','B'])
    parser.add_argument('--live',action='store_true',help='Read the pinned pilot with operator credentials')
    args=parser.parse_args()
    gateway=Gateway(args.live)
    CURRENT.set(gateway.issue(args.persona))
    gateway.server.run(transport='stdio')
