"""livecode server.
"""
from starlette.applications import Starlette
from starlette.endpoints import WebSocketEndpoint
from starlette.responses import StreamingResponse, PlainTextResponse
from starlette.routing import Route, WebSocketRoute, Mount
from starlette.templating import Jinja2Templates
from starlette.staticfiles import StaticFiles
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
import asyncio
import json

from .kernel import Kernel
from .utils import templates_dir, static_dir, codemirror_dir
from .msgtypes import ExecMessage
from .rules import RunRefused

templates = Jinja2Templates(directory=templates_dir)

async def home(request):
    return templates.TemplateResponse('index.html', {'request': request})

class LiveCode(WebSocketEndpoint):
    """The websocket endpoint for livecode.

    Our copy: a run happens in its own task (`self._run_task`), so this endpoint still reads the socket during the run and
    sees when the client leaves. Then on_disconnect stops the run, and the kernel cleans up.
    """
    encoding = 'json'
    _run_task = None

    async def on_connect(self, ws):
        await ws.accept()
        await ws.send_json({"msgtype": "welcome", "message": "welcome to livecode"})

    async def on_receive(self, ws, msg):
        """This function is called whenever a message is received from the client.
        """
        # TODO: validate the msg
        msgtype = msg.get("msgtype")
        if msgtype == "ping":
            await self.on_ping(ws, msg)
        elif msgtype == "quit":
            await self.on_quit(ws, msg)
        elif msgtype == "exec":
            await self.on_exec(ws, ExecMessage(msg))
        else:
            await self.on_unknown_message(ws, msg)

    async def on_ping(self, ws, msg):
        await ws.send_json({"msgtype": "pong"})

    async def on_quit(self, ws, msg):
        await ws.send_json({"msgtype": "goodbye"})
        await ws.close()

    async def on_exec(self, ws, msg: ExecMessage):
        if self._run_task is None:  # one run per socket (livecode.js opens a new socket for each run)
            self._run_task = asyncio.create_task(self._send_run(ws, msg))

    async def _send_run(self, ws, msg: ExecMessage):
        try:
            async for kmsg in Kernel(msg.runtime).execute(msg):
                await ws.send_json(kmsg)
        except RunRefused as e:
            await ws.send_json({"msgtype": "error", "error": str(e)})
        await ws.close()

    async def on_disconnect(self, ws, close_code):
        if self._run_task is not None:
            self._run_task.cancel()  # no effect when the run has ended

    async def on_unknown_message(self, ws, msg):
        msgtype = msg.get("msgtype")
        await ws.send_json({
            "msgtype": "error",
            "error": f"Unknown message type: {msgtype}",
            "msg": msg
        })


async def livecode_exec(request):
    """Simple API endpoint to execute code and get all the output in the response.
    """
    data = await request.json()
    exec_msg = ExecMessage(data)
    messages = Kernel(exec_msg.runtime).execute(exec_msg)

    # Our copy: the rules run on the first step, so take it before the answer starts. A refused run gets 400.
    try:
        first = [await anext(messages)]
    except RunRefused as e:
        return PlainTextResponse(str(e), status_code=400)
    except StopAsyncIteration:
        first = []

    # When raw_output is set, the JSON is sent directly without filtering
    raw = data.get("raw_output")

    async def process():
        async def all_messages():
            for msg in first:
                yield msg
            async for msg in messages:
                yield msg

        async for msg in all_messages():
            if raw:
                yield json.dumps(msg) + "\n"
            else:
                if msg['msgtype'] == 'write':
                    yield msg['data']

    return StreamingResponse(process(), media_type='text/plain')

middleware = [
    Middleware(CORSMiddleware,
        allow_origins=['*'],
        allow_methods=['GET', 'POST'])
]
app = Starlette(
    routes=[
        Route('/', home),
        Route('/exec', livecode_exec, methods=['POST']),
        WebSocketRoute("/livecode", LiveCode),
        Mount('/static/codemirror', app=StaticFiles(directory=codemirror_dir), name="codemirror"),
        Mount('/static', app=StaticFiles(directory=static_dir), name="static"),
    ],
    middleware=middleware)
