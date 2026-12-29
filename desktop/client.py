import argparse
import queue
import socket
import threading
import time
from pathlib import Path
from tkinter import messagebox
from picker import Picker
from protocol import APP_NAME, PORT, LIMIT, net, receive, filename_ok
from gui import ChatWindow, LoginWindow

PING_INTERVAL = 15.0
DEAD_TIMEOUT = 35.0
BACKOFF_STEPS = (1, 2, 4, 8, 10)


class Client:
    def __init__(self, host, hosting=False, token=''):
        self.hosting = hosting
        self.host = host
        self.token = token
        self.closing = False
        self.joined = False
        self.conn_id = 0
        self.login_window = LoginWindow(self, ('Helvetica',13))
        name = self.login_window.login
        if not name:
            return
        if not self.token and getattr(self.login_window, 'token', ''):
            self.token = self.login_window.token
        try:
            self.sock = self._connect_socket()
        except OSError as exc:
            messagebox.showerror(APP_NAME,str(exc))
            return
        self.main_window = ChatWindow(self, ('Helvetica',13))
        self.events = queue.Queue(16)
        self.outbox = queue.Queue(16)
        self._start_writer()
        threading.Thread(target=self.listen, daemon=True).start()
        self.poll()
        self.main_window.run()

    def _connect_socket(self):
        sock = socket.create_connection((self.host, PORT), timeout=5)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        except OSError:
            pass
        sock.settimeout(PING_INTERVAL)
        name = self.login_window.login
        join_payload = f'{name};{self.token}'.encode() if self.token else name.encode()
        net.send_msg(sock, net.MSG_TYPE_JOIN, join_payload)
        return sock

    def _start_writer(self):
        self.conn_id += 1
        gen = self.conn_id
        sock = self.sock
        threading.Thread(target=self.write, args=(sock, gen), daemon=True).start()

    def _queue_control(self, kind, data=b''):
        try:
            self.outbox.put_nowait((kind, data))
        except queue.Full:
            pass

    def _clear_outbox(self):
        while True:
            try:
                self.outbox.get_nowait()
            except queue.Empty:
                break

    def listen(self):
        attempt = 0
        while not self.closing:
            sock = self.sock
            last_seen = time.monotonic()
            reconnecting_check = attempt > 0
            try:
                while not self.closing:
                    try:
                        kind, data = receive(sock)
                    except TimeoutError:
                        if time.monotonic() - last_seen >= DEAD_TIMEOUT:
                            raise EOFError
                        self._queue_control(net.MSG_TYPE_PING, b'')
                        continue
                    last_seen = time.monotonic()
                    if kind == net.MSG_TYPE_PING:
                        self._queue_control(net.MSG_TYPE_PONG, b'')
                        continue
                    if kind == net.MSG_TYPE_PONG:
                        continue
                    if reconnecting_check:
                        if kind == net.MSG_TYPE_JOIN:
                            reconnecting_check = False
                            attempt = 0
                            self.events.put(('RECONNECTED', b''))
                            self.events.put((kind, data))
                            continue
                        if kind == net.MSG_TYPE_ERROR:
                            self.closing = True
                            self.events.put((None, data))
                            return
                    if kind == net.MSG_TYPE_JOIN:
                        self.joined = True
                    self.events.put((kind, data))
            except (EOFError, OSError, ValueError):
                pass
            try:
                sock.close()
            except OSError:
                pass
            if self.hosting or self.closing or not self.joined:
                if not self.closing:
                    self.events.put((None, b'Disconnected. Restart the client to reconnect.'))
                return
            self._clear_outbox()
            while not self.closing:
                delay = BACKOFF_STEPS[min(attempt, len(BACKOFF_STEPS) - 1)]
                attempt += 1
                self.events.put(('RECONNECTING', str(attempt).encode()))
                deadline = time.monotonic() + delay
                while not self.closing and time.monotonic() < deadline:
                    time.sleep(0.2)
                if self.closing:
                    return
                try:
                    self.sock = self._connect_socket()
                    self._start_writer()
                    break
                except OSError:
                    continue

    def write(self, sock, gen):
        try:
            while gen == self.conn_id and not self.closing:
                try:
                    kind, data = self.outbox.get(timeout=0.5)
                except queue.Empty:
                    continue
                if gen != self.conn_id or self.closing:
                    break
                net.send_msg(sock, kind, data)
        except (ConnectionError, OSError):
            try:
                sock.close()
            except OSError:
                pass

    def send(self,kind,target,body):
        if not target:
            messagebox.showwarning(APP_NAME,"Select a recipient first.")
            return False
        try:
            self.outbox.put_nowait((kind,target.encode()+b';'+body))
            return True
        except queue.Full:
            messagebox.showwarning(APP_NAME,'Busy sending. Please try again.')
            return False

    def attach(self):
        target = self.main_window.target
        path = Picker(self.main_window.root, "Send to " + ("Group chat" if target=="ALL" else target)).show()
        if not path:
            return
        try:
            filename = Path(path).name
            if not filename_ok(filename):
                raise ValueError('Please use a short filename without colons or slashes.')
            with open(path,'rb') as f:
                filedata = f.read(LIMIT+1)
            if len(filedata)>LIMIT:
                raise ValueError('Maximum file size is 10 MiB.')
            payload = filename.encode() + b"::" + filedata
            if self.send(net.MSG_TYPE_FILE,target,payload):
                self.main_window.add(self.login_window.login,target,filename,True)
        except (ValueError,OSError) as exc:
            messagebox.showerror(APP_NAME,str(exc))

    def save(self,sender,body):
        raw, data = body.split(b'::',1)
        name = raw.decode()
        if not filename_ok(name) or len(data)>LIMIT:
            raise ValueError('Invalid attachment')
        path = Picker(self.main_window.root, f"{sender} sent {name} ({len(data):,} bytes)", name).show()
        if path:
            with open(path,'xb') as out:
                out.write(data)
            return f'Saved {Path(path).name}'
        return f'Declined {name}'

    def poll(self):
        w = self.main_window
        try:
            for _ in range(8):
                kind, data = self.events.get_nowait()
                if kind == 'RECONNECTING':
                    w.set_reconnecting(int(data.decode()))
                elif kind == 'RECONNECTED':
                    w.set_reconnected()
                elif kind == net.MSG_TYPE_JOIN:
                    w.update_login_list(data.decode().split(';'))
                elif kind in (net.MSG_TYPE_TEXT,net.MSG_TYPE_FILE):
                    sender,target,body = data.split(b';',2)
                    text = self.save(sender.decode(),body) if kind == net.MSG_TYPE_FILE else body.decode()
                    w.add(sender.decode(),target.decode(),text,kind == net.MSG_TYPE_FILE)
                else:
                    if kind is None:
                        w.disconnect()
                        if data and data != b'Disconnected. Restart the client to reconnect.':
                            messagebox.showinfo(APP_NAME, data.decode())
                        return
                    else:
                        messagebox.showinfo(APP_NAME,data.decode())
        except queue.Empty:
            pass
        except (OSError,ValueError) as exc:
            messagebox.showerror(APP_NAME,str(exc))
        w.root.after(35,self.poll)

    def notify_server(self,*args):
        self.closing = True
        self.conn_id += 1
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('host', nargs='?', default='127.0.0.1')
    parser.add_argument('--token', default='')
    args = parser.parse_args()
    Client(args.host, token=args.token)
