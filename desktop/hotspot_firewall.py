"""Optional Linux UFW control for a phone hosting this laptop's Wi-Fi."""
import ipaddress
import json
from pathlib import Path
import re
import shlex
import subprocess
from tkinter import messagebox
import tkinter as tk

from invite import private_host
from protocol import PORT
from gui import FIELD, INK, DIM, ACCENT, SIDE, face

TAG = 'HermesHotspot'
RULES = Path('/etc/ufw/user.rules')


def current_pair(address):
    """Use the directly connected Wi-Fi gateway only, never a VPN or Docker route."""
    if not private_host(address):
        return None
    try:
        routes = json.loads(subprocess.check_output(
            ['ip', '-j', '-4', 'route', 'show', 'default'], timeout=2))
        for route in routes:
            dev = route.get('dev', '')
            gateway = route.get('gateway', '')
            if not re.fullmatch(r'wl[\w.-]{1,13}', dev, re.ASCII):
                continue
            if route.get('prefsrc') != address or not private_host(gateway) or gateway == address:
                continue
            links = json.loads(subprocess.check_output(
                ['ip','-j','-4','addr','show','dev',dev], timeout=2))
            for link in links:
                for addr in link['addr_info']:
                    if addr.get('local') != address:
                        continue
                    subnet = ipaddress.ip_network(f"{address}/{addr['prefixlen']}", strict=False)
                    if ipaddress.ip_address(gateway) in subnet:
                        return dev, gateway, address
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    return None


def saved_rules(text):
    # Only offer removal for exact, tagged, single-host rules created by Hermes.
    pattern = rf'### tuple ### allow tcp {PORT} ([0-9.]+) any ([0-9.]+) in_(wl[\w.-]{{1,13}}) comment={TAG.encode().hex()}'
    result = []
    for line in text.splitlines():
        m = re.fullmatch(pattern, line, re.ASCII)
        if m:
            laptop, phone, dev = m.groups()
            if private_host(laptop) and private_host(phone):
                result.append((dev, phone, laptop))
    return result


def command(pair, remove=False):
    dev, phone, laptop = pair
    return ['/usr/bin/sudo','/usr/bin/ufw'] + (['delete'] if remove else []) + [
        'allow','in','on',dev,'proto','tcp','from',phone,'to',laptop,
        'port',str(PORT),'comment',TAG]


def change(parent, address, pair, remove=False):
    dev, phone, laptop = pair
    cmd = command(pair, remove)
    summary = f'{phone} → {laptop} on {dev}, TCP {PORT}'
    question = ('Remove this saved firewall exception?' if remove else
                'Is your own trusted phone hosting this Wi-Fi? Only allow access if it is.')
    if not messagebox.askyesno('Hermes · Firewall',f'{question}\n\n{summary}\n\n'
        'This updates a persistent UFW rule. Approve in the system terminal.\n\n'
        + shlex.join(cmd),parent=parent,default='no'):
        return
    try:
        text = RULES.read_text()
        if remove:
            if pair not in saved_rules(text):
                raise ValueError('Rule changed. Reopen the launcher.')
        elif current_pair(address.get().strip()) != pair:
            raise ValueError('Wi-Fi changed. Check the current addresses and retry.')
        elif f'### tuple ### allow tcp {PORT} {laptop} any {phone} in_{dev}\n' in text or any(
                line.startswith(f'### tuple ### allow tcp {PORT} {laptop} any {phone} in_{dev} ')
                for line in text.splitlines()):
            raise ValueError('An equivalent rule already exists. Check UFW status.')
        # The terminal owns authentication. Hermes never handles passwords.
        subprocess.Popen(['/usr/bin/xdg-terminal-exec','--hold','--',*cmd])
    except (OSError, ValueError) as exc:
        messagebox.showerror('Hermes',str(exc),parent=parent)


def controls(root, address):
    try:
        if 'ENABLED=yes' not in Path('/etc/ufw/ufw.conf').read_text().splitlines():
            return
        RULES.read_text()
    except OSError:
        return
    box = tk.Frame(root,bg=SIDE)
    box.pack(fill='x',pady=(0,14))
    previous = None
    def refresh():
        nonlocal previous
        pair = current_pair(address.get().strip())
        try:
            saved = saved_rules(RULES.read_text())
        except OSError:
            saved = []
        if (pair,saved) != previous:
            previous = (pair,saved)
            for widget in box.winfo_children():
                widget.destroy()
            if pair:
                allowed = pair in saved
                tk.Label(box,bg=SIDE,fg=ACCENT if allowed else DIM,font=face(12),
                         text=('UFW rule saved for ' if allowed else 'Wi-Fi gateway  ·  ')+pair[1]).pack(anchor='w')
                if not allowed:
                    tk.Button(box,text='Allow hotspot phone',bg=FIELD,fg=INK,relief='flat',
                              highlightthickness=0,pady=6,cursor='hand2',font=face(14,True),
                              command=lambda:change(root,address,pair)).pack(fill='x',pady=(6,0))
            for rule in saved:
                tk.Button(box,text=f'Remove rule  ·  {rule[1]} → {rule[2]}',bg=FIELD,fg=INK,
                          highlightthickness=0,relief='flat',pady=5,font=face(12),
                          command=lambda r=rule:change(root,address,r,True)).pack(fill='x',pady=(6,0))
        root.after(2500,refresh)
    refresh()
