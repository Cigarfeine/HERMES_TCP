"""Host a desktop chat with optional, temporary Wi-Fi access."""
import json
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox
from server import Server, Peer
from client import Client
from protocol import PORT
from invite import private_host
from gui import SIDE, INK, DIM, FIELD, ACCENT, BG, face
import identity
from hotspot_firewall import controls, wifi_scope, Session


def wifi():
    try:
        links=json.loads(subprocess.check_output(['ip','-j','-4','addr','show','up'],timeout=2))
        return next((a['local'] for link in links if link['ifname'].startswith('wl')
                    for a in link['addr_info'] if a['scope']=='global' and private_host(a['local'])), '')
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):
        return ''


class Launcher:
    def __init__(self):
        self.server = self.session = None
        self.host = ''
        self.busy = False
        self.root = root = tk.Tk()
        root.title('Hermes')
        root.resizable(False,False)
        identity.install(root)
        root.configure(bg=SIDE,padx=30,pady=26)
        tk.Label(root,image=root.mark,bg=SIDE).pack(anchor='w')
        tk.Label(root,text='Host a local chat',bg=SIDE,fg=INK,font=face(21,True)).pack(anchor='w',pady=10)
        tk.Label(root,text='Start the server and sign in to show your QR code.\nUse a trusted hotspot. Messages are unencrypted.',
                 justify='left',bg=SIDE,fg=DIM,font=face(14)).pack(anchor='w')
        self.entry=tk.Entry(root,font=face(18),bg=FIELD,fg=INK,insertbackground=ACCENT,bd=0,highlightthickness=0)
        self.suggested=wifi()
        self.entry.insert(0,self.suggested)
        self.entry.pack(fill='x',pady=16,ipady=9)
        self.share=controls(root,self.entry)
        self.button=tk.Button(root,text='Start server',command=self.start,bg=ACCENT,fg=BG,
            relief='flat',font=face(14,True),highlightthickness=0,pady=7,cursor='hand2')
        self.button.pack(fill='x')
        root.bind('<Return>',lambda e:self.start())
        self.timer=root.after(3000,self.refresh)
        self.poll_timer=None

    def refresh(self):
        current=wifi()
        if current and self.entry.get()==self.suggested and current!=self.suggested:
            self.entry.delete(0,'end')
            self.entry.insert(0,current)
            self.suggested=current
        self.timer=self.root.after(3000,self.refresh)

    def start(self):
        if self.busy:
            return
        try:
            self.host=self.entry.get().strip()
            if not private_host(self.host):
                raise ValueError('Enter the private IPv4 address of your laptop on the hotspot.')
            scope=wifi_scope(self.host)
            if self.share.get() and not scope:
                raise ValueError('Choose the current laptop Wi-Fi address to share with the hotspot.')
            # Reserve the address before asking for approval.
            self.server=Server((self.host,PORT),Peer,bind_and_activate=False)
            self.server.server_bind()
            self.busy=True
            if not self.share.get():
                self.root.quit()
                return
            self.session=Session(scope)
            self.session.authorize()
            self.root.withdraw()
            self.wait=tk.Toplevel(self.root)
            self.wait.title('Hermes · Wi-Fi access')
            self.wait.configure(bg=SIDE,padx=25,pady=24)
            self.wait.protocol('WM_DELETE_WINDOW', self.cancel)
            tk.Label(self.wait,bg=SIDE,fg=INK,font=face(16,True),
                     text='Approve in the system terminal').pack()
            tk.Label(self.wait,bg=SIDE,fg=DIM,font=face(14),
                     text=f'{scope[1]}  →  {self.host}  ·  TCP {PORT}\nOnly while this session is running.').pack(pady=12)
            tk.Button(self.wait,text='Cancel',command=self.cancel,bg=FIELD,fg=INK,
                      relief='flat',highlightthickness=0,font=face(14)).pack(fill='x')
            self.poll_timer=self.root.after(400,self.poll)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self.cancel()
            messagebox.showerror('Hermes',str(exc),parent=self.root)

    def poll(self):
        self.poll_timer=None
        try:
            if self.session.ready():
                self.root.quit()
                return
            self.poll_timer=self.root.after(500,self.poll)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            self.cancel()
            messagebox.showerror('Hermes',str(exc),parent=self.root)

    def cancel(self):
        if self.poll_timer:
            self.root.after_cancel(self.poll_timer)
            self.poll_timer=None
        if hasattr(self,'wait') and self.wait.winfo_exists():
            self.wait.destroy()
        self.cleanup()
        self.busy=False
        self.root.deiconify()

    def cleanup(self):
        try:
            if self.server:
                self.server.server_close()
                self.server=None
        finally:
            if self.session:
                self.session.close()
                self.session=None

    def run(self):
        try:
            self.root.protocol('WM_DELETE_WINDOW',self.root.quit)
            self.root.mainloop()
            self.root.after_cancel(self.timer)
            if hasattr(self.root,'hermes_refresh'):
                self.root.after_cancel(self.root.hermes_refresh)
            self.root.destroy()
            if not self.server or (self.session and not self.session.started):
                return
            self.server.server_activate()
            threading.Thread(target=self.server.serve_forever,daemon=True).start()
            try:
                Client(self.host,hosting=True)
            finally:
                self.server.shutdown()
        finally:
            self.cleanup()


if __name__=='__main__':
    try:
        Launcher().run()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        messagebox.showerror('Hermes',str(exc))
