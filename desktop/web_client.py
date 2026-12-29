"""Same-port HTTP and WebSocket transport. Only serve the bundled local chat."""
import hashlib
import json
import re
import socket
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

APK_DIR = None
_apk_cache = {}
_PUBSPEC_VERSION_RE = re.compile(r'^version:\s*([^\s+]+)\+(\d+)\s*$', re.MULTILINE)


def _find_apk():
    if APK_DIR is not None:
        candidate = Path(APK_DIR) / 'Hermes.apk'
        return candidate if candidate.is_file() else None
    candidates = []
    if getattr(sys, 'frozen', False):
        candidates.append(Path(sys.executable).resolve().parent / 'Hermes.apk')
        candidates.append(ASSETS.parent / 'Hermes.apk')
    else:
        candidates.append(Path(__file__).resolve().parents[1] / 'Hermes.apk')
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _read_apk_version(base_dir: Path):
    meta_path = base_dir / 'apk_version.json'
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            code = int(meta['versionCode'])
            name = str(meta['versionName']).strip()
            if code > 0 and name:
                return code, name
        except (OSError, ValueError, KeyError, TypeError):
            pass
    pubspec = base_dir / 'mobile' / 'pubspec.yaml'
    if pubspec.is_file():
        try:
            m = _PUBSPEC_VERSION_RE.search(pubspec.read_text(encoding='utf-8'))
            if m:
                return int(m.group(2)), m.group(1)
        except (OSError, ValueError):
            pass
    return None


def apk_info():
    apk_path = _find_apk()
    if apk_path is None:
        return None
    version = _read_apk_version(apk_path.parent)
    if version is None:
        return None
    version_code, version_name = version
    try:
        stat = apk_path.stat()
    except OSError:
        return None
    key = (str(apk_path.resolve()), stat.st_mtime_ns, stat.st_size, version_code, version_name)
    cached = _apk_cache.get(key)
    if cached is not None:
        return cached
    digest = hashlib.sha256()
    try:
        with apk_path.open('rb') as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        return None
    info = {
        'path': apk_path,
        'versionCode': version_code,
        'versionName': version_name,
        'size': stat.st_size,
        'sha256': digest.hexdigest(),
    }
    _apk_cache.clear()
    _apk_cache[key] = info
    return info


def _stream_apk(sock, hosts):
    try:
        sock.settimeout(6)
        buf = bytearray()
        while b'\r\n\r\n' not in buf:
            chunk = sock.recv(1024)
            if not chunk or len(buf) + len(chunk) > 8192:
                return
            buf.extend(chunk)
        header_block = bytes(buf).split(b'\r\n\r\n', 1)[0].decode('latin-1', errors='replace')
        host_values = []
        for line in header_block.split('\r\n')[1:]:
            if ':' in line:
                k, v = line.split(':', 1)
                if k.strip().lower() == 'host':
                    host_values.append(v.strip())
        if len(host_values) != 1 or host_values[0] not in hosts:
            sock.sendall(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 10\r\nConnection: close\r\n\r\nWrong host')
            return
        info = apk_info()
        if info is None:
            sock.sendall(b'HTTP/1.1 404 Not Found\r\nContent-Length: 9\r\nConnection: close\r\n\r\nNot found')
            return
        sock.settimeout(60)
        headers = (
            f"HTTP/1.1 200 OK\r\n"
            f"Content-Type: application/vnd.android.package-archive\r\n"
            f"Content-Length: {info['size']}\r\n"
            f'Content-Disposition: attachment; filename="Hermes.apk"\r\n'
            f"X-Content-Type-Options: nosniff\r\n"
            f"Cache-Control: no-store\r\n"
            f"Connection: close\r\n\r\n"
        ).encode('ascii')
        sock.sendall(headers)
        with info['path'].open('rb') as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                sock.sendall(chunk)
    except OSError:
        pass
    finally:
        try:
            sock.close()
        except OSError:
            pass


def open_browser(sock, server):
    ip, port = sock.getsockname()[:2]
    hosts = {f'{ip}:{port}'}
    if ip == '127.0.0.1':
        hosts.add(f'localhost:{port}')
    origins = ['http://'+host for host in hosts]

    try:
        head = sock.recv(1024, socket.MSG_PEEK)
    except OSError:
        return None
    if head.startswith(b'GET /update/Hermes.apk ') or head.startswith(b'GET /update/Hermes.apk?'):
        _stream_apk(sock, hosts)
        return None

    def route(conn, req):
        if req.headers.get_all('Host') not in [[h] for h in hosts]:
            return conn.respond(403,'Wrong host')
        path = req.path.split('?', 1)[0]
        if path == '/socket':
            return None
        if path == '/update/info':
            info = apk_info()
            if info is None:
                return conn.respond(404,'No update available')
            payload = {
                'versionCode': info['versionCode'],
                'versionName': info['versionName'],
                'size': info['size'],
                'sha256': info['sha256'],
            }
            content = json.dumps(payload).encode('utf-8')
            headers = Headers({
                'Content-Type': 'application/json',
                'Content-Length': str(len(content)),
                'X-Content-Type-Options': 'nosniff',
                'Cache-Control': 'no-store',
                'Connection': 'close',
            })
            return Response(200, 'OK', headers, content)
        if path not in FILES:
            return conn.respond(404,'Unknown path')
        name, mime = FILES[path]
        content = (ASSETS/name).read_bytes()
        headers = Headers({'Content-Type':mime,'Content-Length':str(len(content)),
            'X-Content-Type-Options':'nosniff','Cache-Control':'no-store','Connection':'close',
            'Content-Security-Policy':"default-src 'self'; connect-src 'self' " + ' '.join('ws://'+h for h in hosts) + "; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"})
        return Response(200,'OK',headers,content)

    protocol = ServerProtocol(origins=origins,max_size=LIMIT+512)
    ws = ServerConnection(sock,protocol,server,close_timeout=2)
    ws.handshake(process_request=route,server_header=None,timeout=6)
    if ws.response is None or ws.response.status_code != 101:
        return None
    ws.start_keepalive()
    return ws


def read(ws, timeout=None):
    try:
        frame = ws.recv(timeout=timeout)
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
