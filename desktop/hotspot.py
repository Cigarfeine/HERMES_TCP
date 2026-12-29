"""Launch the desktop client and a server on one local Wi-Fi address."""
import ipaddress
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
from hotspot_firewall import controls

def wifi():
    try:
        links=json.loads(subprocess.check_output(['ip','-j','-4','addr','show','up']))
        return next(a['local'] for link in links if link['ifname'].startswith('wl')
                    for a in link['addr_info'] if a['scope']=='global')
    except (OSError,ValueError,StopIteration,subprocess.SubprocessError):
        return ''

def refresh():
    global suggested
    current=wifi()
    if current and entry.get()==suggested and current!=suggested:
        entry.delete(0,'end')
        entry.insert(0,current)
        suggested=current
    global refresh_timer
    refresh_timer=root.after(3000,refresh)

def start():
    try:
        address=ipaddress.IPv4Address(entry.get().strip())
        if not private_host(address):
            raise ValueError
        server=Server((str(address),PORT),Peer)
    except ValueError:
        messagebox.showerror('Hermes','Enter the private IPv4 address of your laptop on the hotspot.')
        return
    except OSError as exc:
        messagebox.showerror('Hermes',str(exc))
        return
    root.after_cancel(refresh_timer)
    root.destroy()
    with server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            Client(str(address),hosting=True)
        finally:
            server.shutdown()

if __name__=='__main__':
    root=tk.Tk()
    root.title('Hermes')
    identity.install(root)
    root.configure(bg=SIDE,padx=30,pady=30)
    tk.Label(root,image=root.mark,bg=SIDE).pack(anchor='w')
    tk.Label(root,text='Host a local chat',bg=SIDE,fg=INK,font=face(21,True)).pack(anchor='w',pady=12)
    tk.Label(root,text='Start the server and sign in to show your QR code.\nUse a trusted hotspot. Messages are unencrypted.',
             justify='left',bg=SIDE,fg=DIM,font=face(14)).pack(anchor='w')
    entry=tk.Entry(root,font=face(18),bg=FIELD,fg=INK,insertbackground=ACCENT,bd=0,highlightthickness=0)
    suggested=wifi()
    entry.insert(0,suggested)
    refresh_timer=root.after(3000,refresh)
    entry.pack(fill='x',pady=20,ipady=9)
    controls(root,entry)
    tk.Button(root,text='Start server',command=start,bg=ACCENT,fg=BG,relief='flat',
              font=face(14,True),highlightthickness=0).pack(fill='x',ipady=5)
    root.bind('<Return>',lambda e:start())
    root.mainloop()
