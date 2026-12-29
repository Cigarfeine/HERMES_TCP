"""Session-scoped access for Hermes on Linux Wi-Fi with UFW.

Only system utilities run with admin privileges. The transient unit watches
a pipe reader owned by the launcher. EOF on normal exit or a crash triggers
ExecStopPost. No Wi-Fi-wide rule is stored in /etc/ufw.
"""
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import time
import tkinter as tk
from tkinter import messagebox

from gui import FIELD, INK, DIM, ACCENT, SIDE, face
from invite import NETWORKS, private_host
from protocol import PORT

TAG = 'HermesHotspot'
RULES = Path('/etc/ufw/user.rules')
INTERFACE = r'wl[A-Za-z0-9_.-]{1,13}'
TERMINAL = '/usr/bin/xdg-terminal-exec'


def wifi_scope(address, links=None):
    """Match the selected laptop address to its actual connected Wi-Fi subnet."""
    if not private_host(address):
        return None
    try:
        if links is None:
            links = json.loads(subprocess.check_output(
                ['ip','-j','-4','addr','show','up'], timeout=2))
        for link in links:
            dev = link['ifname']
            if not re.fullmatch(INTERFACE, dev):
                continue
            for addr in link['addr_info']:
                if addr['local'] != address or addr.get('scope') != 'global':
                    continue
                network = ipaddress.IPv4Interface(f"{address}/{addr['prefixlen']}").network
                if network.prefixlen <= 30 and any(network.subnet_of(n) for n in NETWORKS):
                    return dev, str(network), address
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    return None


def saved_rules(text):
    """Recognize only the phone rules tagged by the previous launcher."""
    pattern = rf'### tuple ### allow tcp {PORT} ([0-9.]+) any ([0-9.]+) in_({INTERFACE}) comment={TAG.encode().hex()}'
    result = []
    for line in text.splitlines():
        m = re.fullmatch(pattern, line)
        if m:
            laptop, phone, dev = m.groups()
            if private_host(laptop) and private_host(phone):
                result.append((dev, phone, laptop))
    return result


def remove_old(root, pair):
    dev, phone, laptop = pair
    if not messagebox.askyesno('Hermes · Remove old rule',
            f'Remove the saved phone-only rule for {phone} → {laptop} on {dev}?\n'
            'The temporary Wi-Fi setting works without this rule.', parent=root, default='no'):
        return
    try:
        if pair not in saved_rules(RULES.read_text()):
            raise ValueError('Rule changed. Reopen the launcher.')
        subprocess.Popen([TERMINAL,'--hold','--','/usr/bin/sudo','/usr/bin/ufw',
            'delete','allow','in','on',dev,'proto','tcp','from',phone,'to',laptop,
            'port',str(PORT),'comment',TAG])
    except (OSError,ValueError) as exc:
        messagebox.showerror('Hermes',str(exc),parent=root)


def unit_command(scope, unit, pid):
    dev, subnet, laptop = scope
    network = ipaddress.IPv4Network(subnet)
    if not (re.fullmatch(INTERFACE, dev) and re.fullmatch('hermes-[0-9a-f]{16}',unit)
            and isinstance(pid,int) and pid>1 and network.prefixlen<=30
            and any(network.subnet_of(n) for n in NETWORKS)
            and ipaddress.IPv4Address(laptop) in network):
        raise ValueError('Invalid Wi-Fi session')
    # Append after existing user policy. The unique comment is part of the
    # deletion match, so cleanup cannot delete an equivalent pre-existing rule.
    rule = (f'ufw-user-input -i {dev} -s {network} -d {laptop}/32 '
            f'-p tcp --dport {PORT} -m comment --comment {unit} -j ACCEPT')
    return ['/usr/bin/systemd-run','--quiet','--unit='+unit,'--property=Type=exec',
            f'--property=ConditionPathExists=/proc/{pid}',
            '--property=ExecStartPre=/usr/bin/iptables -w 5 -A '+rule,
            '--property=ExecStopPost=/usr/bin/iptables -w 5 -D '+rule,
            '/usr/bin/tail','--pid='+str(pid),'-s','0.25','-f','/dev/null']


def unit_state(unit):
    return subprocess.run(['/usr/bin/systemctl','is-active',unit+'.service'],
        capture_output=True,text=True,timeout=3).stdout.strip()


class Session:
    def __init__(self, scope):
        self.scope = scope
        self.unit = 'hermes-'+secrets.token_hex(8)
        self.watch = None
        self.started = False

    def authorize(self):
        if wifi_scope(self.scope[2]) != self.scope:
            raise ValueError('Wi-Fi changed. Check the address and try again.')
        # The only writer is this process. Even SIGKILL closes its end.
        self.watch = subprocess.Popen(['/usr/bin/cat'],stdin=subprocess.PIPE,
                                      stdout=subprocess.DEVNULL)
        command = unit_command(self.scope,self.unit,self.watch.pid)
        env = os.environ.copy()
        if 'LD_LIBRARY_PATH_ORIG' in env:
            env['LD_LIBRARY_PATH'] = env.pop('LD_LIBRARY_PATH_ORIG')
        else:
            env.pop('LD_LIBRARY_PATH',None)
        subprocess.Popen([TERMINAL,'--','/usr/bin/sudo',*command],env=env)
        self.deadline = time.monotonic()+90

    def ready(self):
        state = unit_state(self.unit)
        if state=='failed':
            raise RuntimeError('The temporary rule failed. Check UFW and your Wi-Fi interface.')
        if time.monotonic() > self.deadline:
            raise RuntimeError('Approval timed out. Please start again.')
        if state=='active':
            if self.watch.poll() is not None or wifi_scope(self.scope[2]) != self.scope:
                raise RuntimeError('The Wi-Fi session changed. Reopen Hermes.')
            self.started = True
        return self.started

    def close(self):
        if self.watch is None:
            return
        self.watch.stdin.close()
        self.watch.wait(timeout=3)
        self.watch = None
        if self.started:
            for _ in range(32):
                state = unit_state(self.unit)
                if state == 'inactive':
                    return
                if state == 'failed':
                    break
                time.sleep(.2)
            raise RuntimeError(f'Check firewall cleanup with systemctl status {self.unit}.service')


def controls(root, entry):
    enabled = tk.BooleanVar(root,False)
    try:
        if 'ENABLED=yes' not in Path('/etc/ufw/ufw.conf').read_text().splitlines():
            return enabled
    except OSError:
        return enabled
    box = tk.Frame(root,bg=SIDE)
    box.pack(fill='x',pady=(0,16))
    tk.Label(box,text='Network access',bg=SIDE,fg=INK,font=face(14,True)).pack(anchor='w')
    for title,value in [('Everyone on this Wi-Fi',True),('Keep existing firewall settings',False)]:
        tk.Radiobutton(box,text=title,variable=enabled,value=value,bg=SIDE,fg=INK,
            activebackground=SIDE,activeforeground=ACCENT,selectcolor=FIELD,bd=0,highlightthickness=0,
            font=face(14),pady=4,cursor='hand2').pack(anchor='w')
    detail=tk.Label(box,bg=SIDE,fg=DIM,font=face(12),justify='left',wraplength=355)
    detail.pack(anchor='w',pady=(5,0))
    old=tk.Frame(box,bg=SIDE)
    old.pack(fill='x')
    def refresh(*_):
        scope=wifi_scope(entry.get().strip())
        if enabled.get():
            detail.config(text=(f'{scope[1]} · {scope[0]} · TCP {PORT}\n'
                'One admin approval. Access ends when hosting stops.' if scope else
                'Choose the laptop address on a private Wi-Fi network.'))
        else:
            detail.config(text='No new rule. Existing restrictions still apply.')
    entry.bind('<KeyRelease>',refresh)
    enabled.trace_add('write',refresh)
    def render():
        refresh()
        try:
            saved=saved_rules(RULES.read_text())
        except OSError:
            saved=[]
        for child in old.winfo_children():
            child.destroy()
        for rule in saved:
            tk.Button(old,text=f'Remove saved phone rule · {rule[1]}',bg=FIELD,fg=INK,
                highlightthickness=0,relief='flat',pady=6,font=face(12),cursor='hand2',
                command=lambda r=rule:remove_old(root,r)).pack(fill='x',pady=(10,0))
        root.hermes_refresh=root.after(3000,render)
    render()
    return enabled
