"""Same-port HTTP and WebSocket transport. Only serve the bundled local chat."""
import sys
from pathlib import Path
from websockets.server import ServerProtocol
from websockets.sync.server import ServerConnection
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response
from websockets.datastructures import Headers
from protocol import LIMIT

ASSETS = (Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]) / "docs"
FILES = {'/': ('room.html','text/html; charset=utf-8'),
         '/ui.css': ('ui.css','text/css'),
         '/chat.js': ('chat.js','text/javascript'),
         **{'/'+n+'.png': (n+'.png','image/png') for n in ('icon','mark','type','sky')}}


def open_browser(sock, server):
    ip, port = sock.getsockname()[:2]
    hosts = {f'{ip}:{port}'}
    if ip == '127.0.0.1':
        hosts.add(f'localhost:{port}')
    origins = ['http://'+host for host in hosts]

    def route(conn, req):
        if req.headers.get_all('Host') not in [[h] for h in hosts]:
            return conn.respond(403,'Wrong host')
        if req.path == '/socket':
            return None
        if req.path not in FILES:
            return conn.respond(404,'Unknown path')
        name, mime = FILES[req.path]
        content = (ASSETS/name).read_bytes()
        headers = Headers({'Content-Type':mime,'Content-Length':str(len(content)),
            'X-Content-Type-Options':'nosniff','Cache-Control':'no-store','Connection':'close',
            'Content-Security-Policy':"default-src 'self'; connect-src " + ' '.join('ws://'+h for h in hosts) + "; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"})
        return Response(200,'OK',headers,content)

    protocol = ServerProtocol(origins=origins,max_size=LIMIT+512)
    ws = ServerConnection(sock,protocol,server,close_timeout=2)
    ws.handshake(process_request=route,server_header=None,timeout=6)
    if ws.response is None or ws.response.status_code != 101:
        return None
    ws.start_keepalive()
    return ws


def read(ws):
    try:
        frame = ws.recv()
    except ConnectionClosed as exc:
        raise EOFError from exc
    if not isinstance(frame,bytes) or not frame:
        raise ValueError('Expected a binary frame')
    return frame[:1],frame[1:]


def write(ws, kind, data):
    try:
        ws.send(kind+data)
    except ConnectionClosed as exc:
        raise ConnectionError from exc
