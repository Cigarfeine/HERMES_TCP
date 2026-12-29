import socket
import threading
import queue
import sys
from pathlib import Path
from tkinter import messagebox
from picker import Picker
from protocol import APP_NAME, PORT, LIMIT, net, receive, filename_ok
from gui import ChatWindow, LoginWindow

class Client:
    def __init__(self, host, hosting=False):
        self.hosting = hosting
        self.host = host
        self.login_window = LoginWindow(self, ('Helvetica',13))
        name = self.login_window.login
        if not name:
            return
        try:
            self.sock = socket.create_connection((host, PORT),timeout=5)
            self.sock.settimeout(None)
            net.send_msg(self.sock, net.MSG_TYPE_JOIN, name.encode())
        except OSError as exc:
            messagebox.showerror(APP_NAME,str(exc))
            return
        self.main_window = ChatWindow(self, ('Helvetica',13))
        self.events = queue.Queue(4)
        self.outbox = queue.Queue(8)
        for task in (self.listen,self.write):
            threading.Thread(target=task,daemon=True).start()
        self.poll()
        self.main_window.run()

    def listen(self):
        try:
            while True:
                self.events.put(receive(self.sock))
        except (EOFError,OSError,ValueError):
            self.events.put((None,b'Disconnected. Restart the client to reconnect.'))

    def write(self):
        try:
            while True:
                kind, data = self.outbox.get()
                net.send_msg(self.sock,kind,data)
        except ConnectionError:
            self.sock.close()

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
            kind, data = self.events.get_nowait()
            if kind == net.MSG_TYPE_JOIN:
                w.update_login_list(data.decode().split(';'))
            elif kind in (net.MSG_TYPE_TEXT,net.MSG_TYPE_FILE):
                sender,target,body = data.split(b';',2)
                text = self.save(sender.decode(),body) if kind == net.MSG_TYPE_FILE else body.decode()
                w.add(sender.decode(),target.decode(),text,kind == net.MSG_TYPE_FILE)
            else:
                if kind is None:
                    w.disconnect()
                    return
                else:
                    messagebox.showinfo(APP_NAME,data.decode())
        except queue.Empty:
            pass
        except (OSError,ValueError) as exc:
            messagebox.showerror(APP_NAME,str(exc))
        w.root.after(35,self.poll)

    def notify_server(self,*args):
        self.sock.close()

if __name__ == '__main__':
    Client(sys.argv[1] if len(sys.argv)>1 else '127.0.0.1')
