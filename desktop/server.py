"""Thread per connection, with one write lock per socket."""
import socketserver
import socket
import web_client
import threading
import argparse
from protocol import PORT, LIMIT, net, receive, filename_ok

users = {}
lock = threading.RLock()

def publish_users():
    with lock:
        peers = list(users.values())
        names = ';'.join(['ALL', *users]).encode()
    for peer in peers:
        peer.send(net.MSG_TYPE_JOIN, names)

class Peer(socketserver.BaseRequestHandler):
    def send(self, kind, data):
        with self.write_lock:
            try:
                if self.ws is None:
                    net.send_msg(self.request, kind, data)
                else:
                    web_client.write(self.ws, kind, data)
            except ConnectionError:
                self.request.close()

    def read_frame(self):
        return receive(self.request) if self.ws is None else web_client.read(self.ws)

    def handle(self):
        self.write_lock = threading.Lock()
        name = None
        self.ws = None
        try:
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
            kind, raw = self.read_frame()
            login = raw.decode().strip()
            if kind != net.MSG_TYPE_JOIN or not login.isprintable() or not 1 <= len(raw) <= 64 or not login or ';' in login or login == 'ALL':
                self.send(net.MSG_TYPE_ERROR,b'Choose a different name (1-64 bytes, no semicolons).')
                return
            with lock:
                if login in users:
                    self.send(net.MSG_TYPE_ERROR,b'Name already taken.')
                    return
                name = login
                users[name] = self
            publish_users()
            while True:
                kind, data = self.read_frame()
                dest, body = data.split(b';',1)
                target = dest.decode()
                if kind == net.MSG_TYPE_FILE:
                    filename, contents = body.split(b'::',1)
                    if not filename_ok(filename.decode()) or len(contents)>LIMIT:
                        raise ValueError
                elif kind == net.MSG_TYPE_TEXT:
                    body.decode()
                else:
                    raise ValueError
                with lock:
                    peers = [p for n,p in users.items() if n != name and target in ('ALL', n)]
                if not peers:
                    self.send(net.MSG_TYPE_ERROR,b'No other recipient online.')
                for peer in peers:
                    peer.send(kind, name.encode()+b';'+dest+b';'+body)
        except (EOFError, OSError, ValueError):
            pass
        finally:
            if name:
                with lock:
                    users.pop(name,None)
                publish_users()
            if self.ws is not None:
                self.ws.close()

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, *args, **kwargs):
        self.socket_closed = threading.Event()
        super().__init__(*args, **kwargs)

    def server_close(self):
        self.socket_closed.set()
        super().server_close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    with Server((parser.parse_args().host,PORT), Peer) as server:
        print('Listening on', server.server_address)
        server.serve_forever()
