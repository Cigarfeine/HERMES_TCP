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

from gui import FIELD, INK, DIM, ACCENT, SIDE, BG, LINE, face, mono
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
    enabled = tk.BooleanVar(root, False)
    try:
        if 'ENABLED=yes' not in Path('/etc/ufw/ufw.conf').read_text().splitlines():
            return enabled
    except OSError:
        return enabled

    top = root.winfo_toplevel()
    panel_bg = root.cget('bg') if hasattr(root, 'cget') else BG
    is_dark = panel_bg.lower() in ('#232323', '#191919', '#000000', '#1a1a1a')
    hdr_fg = '#f1eee7' if is_dark else INK
    dim_fg = '#9e9c96' if is_dark else DIM

    box = tk.Frame(root, bg=panel_bg)
    box.pack(fill='x', pady=(14, 14))

    head = tk.Frame(box, bg=panel_bg)
    head.pack(fill='x')
    tk.Label(head, text='UFW FIREWALL POLICY', bg=panel_bg, fg=hdr_fg, font=mono(11, True)).pack(side='left')
    preview = tk.Label(head, text='', bg=panel_bg, fg=dim_fg, font=mono(10))
    preview.pack(side='right')

    cards = tk.Frame(box, bg=panel_bg)
    cards.pack(fill='x', pady=(8, 0))
    cards.columnconfigure(0, weight=1)
    cards.columnconfigure(1, weight=1)

    options = {}
    specs = [
        (True, 0, 'EVERYONE ON WI-FI', 'Allow subnet to port 8890 for this session, remove on exit.'),
        (False, 1, 'KEEP FIREWALL', 'Leave existing UFW rules untouched; manage port 8890 manually.'),
    ]
    for value, col, title, desc in specs:
        card = tk.Frame(cards, padx=12, pady=10, highlightthickness=1, cursor='hand2')
        card.grid(row=0, column=col, sticky='nsew', padx=(0 if col == 0 else 5, 5 if col == 0 else 0))
        row_top = tk.Frame(card)
        row_top.pack(fill='x')
        lbl_title = tk.Label(row_top, text=title, font=mono(10, True), anchor='w', cursor='hand2')
        lbl_title.pack(side='left')
        dot = tk.Canvas(row_top, width=8, height=8, highlightthickness=0, bd=0, cursor='hand2')
        dot.pack(side='right')
        dot_id = dot.create_oval(1, 1, 7, 7, outline='')
        lbl_desc = tk.Label(card, text=desc, font=face(11), justify='left', wraplength=180, anchor='w', cursor='hand2')
        lbl_desc.pack(anchor='w', pady=(6, 0))
        for w in (card, row_top, lbl_title, dot, lbl_desc):
            w.bind('<Button-1>', lambda e, v=value: enabled.set(v))
        options[value] = (card, row_top, lbl_title, dot, dot_id, lbl_desc)

    detail = tk.Label(box, bg=panel_bg, fg=dim_fg, font=mono(10), justify='left', wraplength=410, anchor='w')
    detail.pack(anchor='w', pady=(8, 0))
    old = tk.Frame(box, bg=panel_bg)
    old.pack(fill='x')

    def style_cards():
        cur = enabled.get()
        for value, (card, row_top, lbl_title, dot, dot_id, lbl_desc) in options.items():
            selected = value == cur
            if selected:
                c_bg = SIDE
                c_fg = '#f1eee7'
                c_sub = '#b6b3ab'
                c_brd = '#525252' if is_dark else SIDE
                d_fill = ACCENT
            else:
                c_bg = '#2b2b2b' if is_dark else FIELD
                c_fg = '#f1eee7' if is_dark else INK
                c_sub = '#9e9c96' if is_dark else DIM
                c_brd = '#3c3c3c' if is_dark else LINE
                d_fill = '#6b6a65' if is_dark else '#c6c2b8'
            card.configure(bg=c_bg, highlightbackground=c_brd)
            row_top.configure(bg=c_bg)
            lbl_title.configure(bg=c_bg, fg=c_fg)
            dot.configure(bg=c_bg)
            dot.itemconfigure(dot_id, fill=d_fill)
            lbl_desc.configure(bg=c_bg, fg=c_sub)

    def refresh(*_):
        style_cards()
        scope = wifi_scope(entry.get().strip())
        if enabled.get():
            if scope:
                preview.config(text=f'{scope[1]} -> :{PORT}/tcp')
                detail.config(text=f'{scope[1]} · {scope[0]} · TCP {PORT} — one admin approval, removed when hosting stops.')
            else:
                preview.config(text='Select Wi-Fi IP')
                detail.config(text='Choose the laptop address on a private Wi-Fi network.')
        else:
            preview.config(text='No rules changed')
            detail.config(text='No new rule. Existing firewall restrictions still apply.')

    entry.bind('<KeyRelease>', refresh, add='+')
    enabled.trace_add('write', refresh)

    def render():
        refresh()
        try:
            saved = saved_rules(RULES.read_text())
        except OSError:
            saved = []
        for child in old.winfo_children():
            child.destroy()
        for rule in saved:
            tk.Button(
                old,
                text=f'Remove saved phone rule  ·  {rule[1]}',
                bg='#2b2b2b' if is_dark else FIELD,
                fg='#f1eee7' if is_dark else INK,
                activebackground='#dedede' if not is_dark else '#3a3a3a',
                activeforeground=INK if not is_dark else '#f1eee7',
                highlightthickness=1, highlightbackground='#3c3c3c' if is_dark else LINE,
                relief='flat', bd=0, pady=7, padx=10, anchor='w', font=mono(10), cursor='hand2',
                command=lambda r=rule: remove_old(top, r),
            ).pack(fill='x', pady=(8, 0))
        top.hermes_refresh = top.after(3000, render)

    render()
    return enabled
