"""Thread per connection, with bounded per-peer outbound queues and heartbeats."""
import argparse
import hmac
import queue
import socket
import socketserver
import threading
import time
import web_client
from protocol import PORT, LIMIT, net, receive, filename_ok, valid_token


class Peer(socketserver.BaseRequestHandler):
    def _write_raw(self, kind, data):
        with self.write_lock:
            try:
                if self.ws is None:
                    net.send_msg(self.request, kind, data)
                else:
                    web_client.write(self.ws, kind, data)
            except (ConnectionError, OSError):
                self.close()

    def _writer(self):
        try:
            while True:
                item = self.outbox.get()
                if item is None:
                    break
                kind, data = item
                if self.closed.is_set():
                    break
                self._write_raw(kind, data)
        except Exception:
            self.close()

    def send(self, kind, data):
        if self.closed.is_set():
            return
        if not self._writer_started:
            self._write_raw(kind, data)
            return
        try:
            self.outbox.put_nowait((kind, data))
        except queue.Full:
            # Drop slow consumers instead of stalling broadcasts or bloating RAM.
            self.close()

    def close(self):
        if self.closed.is_set():
            return
        self.closed.set()
        while True:
            try:
                self.outbox.put_nowait(None)
                break
            except queue.Full:
                try:
                    self.outbox.get_nowait()
                except queue.Empty:
                    break
        if self.ws is not None:
            try:
                self.ws.close()
            except OSError:
                pass
        try:
            self.request.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.request.close()
        except OSError:
            pass

    def read_frame(self, timeout=None):
        if self.ws is None:
            self.request.settimeout(timeout)
            return receive(self.request)
        return web_client.read(self.ws, timeout=timeout)

    def handle(self):
        self.write_lock = threading.Lock()
        self.outbox = queue.Queue(maxsize=self.server.OUTBOX_LIMIT)
        self.closed = threading.Event()
        self._writer_started = False
        name = None
        self.ws = None
        try:
            try:
                self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.request.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            except OSError:
                pass
            # A valid native length starts with 0. Browser requests start with GET.
            self.request.settimeout(10)
            first = self.request.recv(1, socket.MSG_PEEK)
            self.request.settimeout(None)
            if first == b'G':
                self.ws = web_client.open_browser(self.request, self.server)
                if self.ws is None:
                    return
            elif first != b'\x00':
                return
            kind, raw = self.read_frame(timeout=10)
            decoded = raw.decode()
            parts = decoded.split(';', 1)
            login = parts[0].strip()
            supplied = parts[1].strip() if len(parts) > 1 else ''
            if (kind != net.MSG_TYPE_JOIN or not login or not login.isprintable()
                    or not 1 <= len(login.encode()) <= 64 or ';' in login or login == 'ALL'):
                self.send(net.MSG_TYPE_ERROR, b'Choose a different name (1-64 bytes, no semicolons).')
                return
            if self.server.token and (not valid_token(supplied) or not hmac.compare_digest(supplied, self.server.token)):
                self.send(net.MSG_TYPE_ERROR, b'Wrong room code. Scan the QR or enter the code shown on the laptop.')
                return
            with self.server.lock:
                if login in self.server.users:
                    self.send(net.MSG_TYPE_ERROR, b'Name already taken.')
                    return
                name = login
                self.server.users[name] = self
            self._writer_started = True
            threading.Thread(target=self._writer, daemon=True).start()
            self.server.publish_users()
            last_seen = time.monotonic()
            while not self.closed.is_set():
                try:
                    kind, data = self.read_frame(timeout=self.server.PING_INTERVAL)
                except TimeoutError:
                    if time.monotonic() - last_seen >= self.server.DEAD_TIMEOUT:
                        break
                    self.send(net.MSG_TYPE_PING, b'')
                    continue
                last_seen = time.monotonic()
                if kind == net.MSG_TYPE_PING:
                    self.send(net.MSG_TYPE_PONG, b'')
                    continue
                if kind == net.MSG_TYPE_PONG:
                    continue
                dest, body = data.split(b';', 1)
                target = dest.decode()
                if kind == net.MSG_TYPE_FILE:
                    filename, contents = body.split(b'::', 1)
                    if not filename_ok(filename.decode()) or len(contents) > LIMIT:
                        raise ValueError
                elif kind == net.MSG_TYPE_TEXT:
                    body.decode()
                else:
                    raise ValueError
                with self.server.lock:
                    peers = [p for n, p in self.server.users.items() if n != name and target in ('ALL', n)]
                if not peers:
                    self.send(net.MSG_TYPE_ERROR, b'No other recipient online.')
                payload = name.encode() + b';' + dest + b';' + body
                for peer in peers:
                    peer.send(kind, payload)
        except (EOFError, OSError, ValueError):
            pass
        finally:
            if name:
                removed = False
                with self.server.lock:
                    if self.server.users.get(name) is self:
                        self.server.users.pop(name, None)
                        removed = True
                if removed:
                    self.server.publish_users()
            self.close()


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    PING_INTERVAL = 15.0
    DEAD_TIMEOUT = 35.0
    OUTBOX_LIMIT = 64

    def __init__(self, *args, token='', **kwargs):
        self.token = token
        self.users = {}
        self.lock = threading.RLock()
        self.socket_closed = threading.Event()
        super().__init__(*args, **kwargs)

    def publish_users(self):
        with self.lock:
            peers = list(self.users.values())
            names = ';'.join(['ALL', *self.users]).encode()
        for peer in peers:
            peer.send(net.MSG_TYPE_JOIN, names)

    def server_close(self):
        self.socket_closed.set()
        with self.lock:
            peers = list(self.users.values())
            self.users.clear()
        for peer in peers:
            peer.close()
        super().server_close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--token', default='')
    args = parser.parse_args()
    with Server((args.host, PORT), Peer, token=args.token) as server:
        print('Listening on', server.server_address)
        server.serve_forever()
