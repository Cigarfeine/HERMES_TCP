"""Host a desktop chat with optional, temporary Wi-Fi access and editorial ticket launcher."""
import json
import math
import subprocess
import threading
import time
import tkinter as tk
from tkinter import messagebox

from client import Client
from gui import ACCENT, BG, DIM, FIELD, INK, LINE, MONO, SIDE, button, canvas, clear, face, label, make_bezel, mono, tile
from hotspot_firewall import Session, controls, wifi_scope
import identity
from invite import private_host
from protocol import PORT, generate_token
from server import Peer, Server


def wifi():
    try:
        links = json.loads(subprocess.check_output(['ip', '-j', '-4', 'addr', 'show', 'up'], timeout=2))
        return next(
            (a['local'] for link in links if link['ifname'].startswith('wl')
             for a in link['addr_info'] if a['scope'] == 'global' and private_host(a['local'])),
            '',
        )
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return ''


class Launcher:
    def __init__(self):
        self.server = self.session = None
        self.host = ''
        self.busy = False
        self.root = root = tk.Tk()
        root.title('Hermes')
        root.resizable(False, False)
        root.configure(bg='#000000')
        identity.install(root)

        self._phase = 0.0
        self._ripples = []
        self._hover_pt = None
        self.anim_timer = None
        self.poll_timer = None

        outer = make_bezel(root, pad=6, inner_bg=SIDE)
        outer.configure(width=868, height=588)
        outer.pack()

        shell = outer.inner
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(1, weight=1)

        # Top chrome strip matching hermes-desktop.html.
        hdr = tk.Frame(shell, bg='#1e1e1e', height=38)
        hdr.grid(row=0, column=0, columnspan=2, sticky='ew')
        hdr.grid_propagate(False)
        tk.Label(hdr, image=root.mark, bg='#1e1e1e', bd=0).pack(side='left', padx=(14, 8))
        tk.Label(hdr, text='HERMES TCP', bg='#1e1e1e', fg='#f1eee7', font=mono(11, True)).pack(side='left')
        tk.Label(hdr, text='LAUNCHER', bg='#161616', fg='#9e9c96', font=mono(10), padx=8, pady=2).pack(side='left', padx=(12, 0))
        self.hdr_status = tk.Label(hdr, text='PORT 8890  ·  READY', bg='#1e1e1e', fg='#9e9c96', font=mono(10))
        self.hdr_status.pack(side='right', padx=(0, 14))
        self.hdr_dot = tk.Canvas(hdr, width=10, height=10, bg='#1e1e1e', highlightthickness=0, bd=0)
        self.hdr_dot.pack(side='right', padx=(0, 6))
        self.hdr_dot.create_oval(2, 2, 8, 8, fill=ACCENT, outline='')

        # Left column: warm paper editorial host configuration.
        left = tk.Frame(shell, bg=BG, padx=32, pady=26, width=482)
        left.grid(row=1, column=0, sticky='nsew')
        left.pack_propagate(False)

        tk.Label(left, text='desktop/hotspot.py  ·  wlan0', bg=BG, fg=DIM, font=mono(11), anchor='w').pack(anchor='w')
        tk.Label(left, text='Start local host.', bg=BG, fg=INK, font=face(30, True), anchor='w').pack(anchor='w', pady=(6, 4))
        tk.Label(
            left,
            text='Bind one TCP, WebSocket, and HTTP listener on port 8890 for the active private Wi-Fi subnet. Android and browser clients join directly over LAN.',
            justify='left', wraplength=416, bg=BG, fg=DIM, font=face(13), anchor='w',
        ).pack(anchor='w', pady=(0, 18))

        # Bind IPv4 + interface readout row.
        ip_row = tk.Frame(left, bg=BG)
        ip_row.pack(fill='x')
        ip_col = tk.Frame(ip_row, bg=BG)
        ip_col.pack(side='left', fill='x', expand=True, padx=(0, 8))
        lbl_row = tk.Frame(ip_col, bg=BG)
        lbl_row.pack(fill='x')
        tk.Label(lbl_row, text='BIND IPV4', bg=BG, fg=INK, font=mono(10, True)).pack(side='left')
        self.ip_badge = tk.Label(lbl_row, text='RFC 1918', bg=BG, fg=DIM, font=mono(10))
        self.ip_badge.pack(side='right')
        entry_box = tk.Frame(ip_col, bg=FIELD, highlightthickness=1, highlightbackground=LINE, padx=10, pady=6)
        entry_box.pack(fill='x', pady=(5, 0))
        self.entry = tk.Entry(
            entry_box, font=mono(14), bg=FIELD, fg=INK, insertbackground=ACCENT,
            selectbackground='#dedede', selectforeground=INK, bd=0, highlightthickness=0,
        )
        self.suggested = wifi()
        self.entry.insert(0, self.suggested)
        self.entry.pack(fill='x')

        iface_col = tk.Frame(ip_row, bg=BG, width=172)
        iface_col.pack(side='right')
        iface_col.pack_propagate(False)
        tk.Label(iface_col, text='INTERFACE', bg=BG, fg=INK, font=mono(10, True), anchor='w').pack(anchor='w')
        iface_box = tk.Frame(iface_col, bg=FIELD, highlightthickness=1, highlightbackground=LINE, padx=10, pady=8)
        iface_box.pack(fill='x', pady=(5, 0))
        self.iface_label = tk.Label(iface_box, text='wlan0  ·  scan', bg=FIELD, fg=INK, font=mono(11), anchor='w')
        self.iface_label.pack(side='left', fill='x', expand=True)
        idot = tk.Canvas(iface_box, width=8, height=8, bg=FIELD, highlightthickness=0, bd=0)
        idot.pack(side='right')
        idot.create_oval(1, 1, 7, 7, fill=ACCENT, outline='')

        # Real UFW controls (returns BooleanVar; renders cards only when UFW ENABLED=yes).
        self.controls_host = tk.Frame(left, bg=BG)
        self.controls_host.pack(fill='x')
        self.share = controls(self.controls_host, self.entry)
        if not self.controls_host.winfo_children():
            note_box = tk.Frame(self.controls_host, bg=FIELD, highlightthickness=1, highlightbackground=LINE, padx=12, pady=10)
            note_box.pack(fill='x', pady=(14, 14))
            tk.Label(note_box, text='UFW FIREWALL POLICY', bg=FIELD, fg=INK, font=mono(10, True), anchor='w').pack(anchor='w')
            tk.Label(
                note_box,
                text='UFW is not active on this host. Port 8890 accepts direct private-LAN connections without extra rules.',
                bg=FIELD, fg=DIM, font=face(11), justify='left', wraplength=390, anchor='w',
            ).pack(anchor='w', pady=(4, 0))

        # Divider + Split-pill Start Server CTA.
        cta_row = tk.Frame(left, bg=BG)
        cta_row.pack(fill='x', side='bottom', pady=(0, 2))
        tk.Frame(left, bg=LINE, height=1).pack(fill='x', side='bottom', pady=(0, 14))

        self.start_canvas = canvas(cta_row, color=BG, width=216, height=46)
        self.start_canvas.pack(side='left')
        self._draw_start_cta()
        # Preserve self.button reference cleanly for callers expecting a widget.
        self.button = self.start_canvas

        tk.Label(
            cta_row,
            text='Trusted hotspot only\nMessages unencrypted',
            bg=BG, fg=DIM, font=mono(10), justify='right',
        ).pack(side='right', pady=6)

        # Right column: #1a1a1a ticket well with perforated 8890 ticket & LAN topology diagram.
        right = tk.Frame(shell, bg='#1a1a1a', padx=22, pady=22, width=374)
        right.grid(row=1, column=1, sticky='nsew')
        right.pack_propagate(False)

        self.ticket = canvas(right, color='#1a1a1a', width=330, height=474)
        self.ticket.pack(fill='both', expand=True)
        self.ticket.bind('<Button-1>', self._on_ticket_click)
        self.ticket.bind('<Motion>', self._on_ticket_motion)
        self.ticket.bind('<Leave>', lambda e: setattr(self, '_hover_pt', None))

        # Bottom chrome footer strip.
        foot = tk.Frame(shell, bg='#1e1e1e', height=28)
        foot.grid(row=2, column=0, columnspan=2, sticky='ew')
        foot.grid_propagate(False)
        tk.Label(foot, text='main  ·  wlan0  ·  unencrypted local Wi-Fi', bg='#1e1e1e', fg='#8c8a84', font=mono(10)).pack(side='left', padx=14)
        tk.Label(foot, text='10 MiB max file size', bg='#1e1e1e', fg='#8c8a84', font=mono(10)).pack(side='right', padx=14)

        self.entry.bind('<KeyRelease>', lambda e: self._sync_readout(), add='+')
        self.share.trace_add('write', lambda *a: self._sync_readout())
        root.bind('<Return>', lambda e: self.start())

        self._sync_readout()
        self._animate()
        self.timer = root.after(3000, self.refresh)

    def _draw_start_cta(self):
        c = self.start_canvas
        clear(c)
        # Split-pill notched CTA: START [notch] SERVER.
        tile(c, 0, 0, 92, 46, 7, SIDE)
        c.create_rectangle(88, 11, 102, 35, fill=SIDE, outline='')
        tile(c, 98, 0, 118, 46, 7, SIDE)
        c.create_oval(92, 7, 98, 13, fill=BG, outline='')
        c.create_oval(92, 33, 98, 39, fill=BG, outline='')
        label(c, 46, 23, 'START', 11, '#f1eee7', True, 'center', MONO)
        label(c, 152, 23, 'SERVER', 11, '#f1eee7', True, 'center', MONO)
        tile(c, 202, 9, 6, 6, 3, ACCENT)
        button(c, 0, 0, 216, 46, self.start)

    def _sync_readout(self):
        host = self.entry.get().strip()
        if not host:
            self.ip_badge.config(text='EMPTY', fg=ACCENT)
            self.iface_label.config(text='wlan0  ·  none')
        elif private_host(host):
            scope = wifi_scope(host)
            self.ip_badge.config(text='RFC 1918', fg=DIM)
            if scope:
                self.iface_label.config(text=f'{scope[0]}  ·  /{scope[1].split("/")[1]}')
            else:
                parts = host.split('.')
                self.iface_label.config(text=f'wlan0  ·  {parts[2]}.0/24')
        else:
            self.ip_badge.config(text='INVALID', fg=ACCENT)
            self.iface_label.config(text='non-LAN IPv4')
        self._draw_ticket()

    def _on_ticket_click(self, event):
        # Fire an interactive radial pulse wave on the LAN topology canvas area.
        if 132 <= event.y <= 306:
            self._ripples.append((event.x, event.y, time.monotonic()))
            if len(self._ripples) > 5:
                self._ripples.pop(0)

    def _on_ticket_motion(self, event):
        if 132 <= event.y <= 306:
            self._hover_pt = (event.x, event.y)
            self.ticket.config(cursor='crosshair')
        else:
            self._hover_pt = None
            self.ticket.config(cursor='')

    def _draw_ticket(self):
        c = self.ticket
        clear(c)
        w, h = 330, 474
        perf_y = 318
        r_notch = 11

        # Ticket card body.
        tile(c, 0, 0, w, h, 8, SIDE, outline='#343434')

        # Exact semicircular side notches aligned with dashed perforation line.
        c.create_oval(-r_notch, perf_y - r_notch, r_notch, perf_y + r_notch, fill='#1a1a1a', outline='#343434')
        c.create_oval(w - r_notch, perf_y - r_notch, w + r_notch, perf_y + r_notch, fill='#1a1a1a', outline='#343434')
        c.create_line(18, perf_y, w - 18, perf_y, fill='#4a4a46', dash=(4, 4))

        # Top ticket header.
        label(c, 22, 26, 'PORT LISTENER', 10, '#8d8b85', True, 'w', MONO)
        state_lbl = 'AWAITING' if self.busy else 'READY'
        label(c, w - 22, 26, state_lbl, 10, ACCENT if self.busy else '#c6c3bc', True, 'e', MONO)

        # Giant 8890 ticket numeral.
        label(c, 22, 76, str(PORT), 64, '#f1eee7', True, 'w', MONO)
        host = self.entry.get().strip()
        scope = wifi_scope(host) if host else None
        dev = scope[0] if scope else 'wlan0'
        label(c, 22, 118, f'LOCAL SUBNET  ·  {dev.upper()}', 10, '#807e79', False, 'w', MONO)

        # LAN topology node diagram inside dark inset canvas area.
        gx0, gy0, gx1, gy1 = 18, 134, w - 18, 298
        c.create_rectangle(gx0, gy0, gx1, gy1, fill='#1a1a1a', outline='#323232')
        cx, cy = (gx0 + gx1) // 2, (gy0 + gy1) // 2

        now = time.monotonic()
        self._ripples = [rp for rp in self._ripples if (now - rp[2]) < 1.6]

        # Subtle monochrome dot grid + hover/click pulse glyph wave.
        for gy in range(gy0 + 12, gy1 - 6, 16):
            for gx in range(gx0 + 12, gx1 - 6, 16):
                color = '#2b2b29'
                if self._hover_pt:
                    hd = math.hypot(gx - self._hover_pt[0], gy - self._hover_pt[1])
                    if hd < 38:
                        color = '#585650'
                for rx, ry, t0 in self._ripples:
                    elapsed = now - t0
                    rad = (elapsed / 1.6) * 190
                    dist = math.hypot(gx - rx, gy - ry)
                    if abs(dist - rad) < 18:
                        color = '#c6c3bc' if elapsed < 0.7 else '#6e6c66'
                c.create_rectangle(gx, gy, gx + 1, gy + 1, fill=color, outline='')

        peers = [
            (gx0 + 50, gy0 + 32, 'android', 0.0),
            (gx1 - 50, gy0 + 32, 'browser', 0.25),
            (gx0 + 50, gy1 - 32, 'desktop', 0.50),
            (gx1 - 50, gy1 - 32, dev, 0.75),
        ]
        for px, py, name, off in peers:
            c.create_line(cx, cy, px, py, fill='#454440', dash=(3, 4))
            t = (self._phase + off) % 1.0
            dx = cx + (px - cx) * t
            dy = cy + (py - cy) * t
            c.create_rectangle(dx - 2, dy - 2, dx + 2, dy + 2, fill=ACCENT, outline='')
            c.create_rectangle(px - 34, py - 12, px + 34, py + 12, fill='#232323', outline='#484742')
            label(c, px, py, name, 10, '#dedbd3', False, 'center', MONO)

        # Center host node.
        c.create_rectangle(cx - 46, cy - 15, cx + 46, cy + 15, fill='#f1eee7', outline='')
        label(c, cx, cy, f'HOST {PORT}', 10, '#232323', True, 'center', MONO)

        # Lower ticket specification rows.
        ufw_tag = 'Scoped' if self.share.get() else 'Manual'
        rows = [
            ('01  ·  TCP + WS + HTTP', str(PORT), '#b5b2aa'),
            ('02  ·  FILE FRAME LIMIT', '10 MiB', '#b5b2aa'),
            ('03  ·  UFW POLICY', ufw_tag, ACCENT if self.share.get() else '#b5b2aa'),
        ]
        ry = perf_y + 28
        for idx, (left_txt, right_txt, right_fg) in enumerate(rows):
            label(c, 22, ry, left_txt, 10, '#dcd9d1', False, 'w', MONO)
            label(c, w - 22, ry, right_txt, 10, right_fg, True, 'e', MONO)
            if idx < 2:
                c.create_line(22, ry + 16, w - 22, ry + 16, fill='#333331')
            ry += 32

        # Bottom bind readout inset.
        bx0, by0, bx1, by1 = 22, h - 46, w - 22, h - 16
        c.create_rectangle(bx0, by0, bx1, by1, fill='#1a1a1a', outline='#343434')
        readout = f'{host}:{PORT}' if host else f'unset:{PORT}'
        label(c, bx0 + 10, (by0 + by1) // 2, readout, 10, '#e6e3dc', False, 'w', MONO)
        valid_tag = 'RFC 1918' if private_host(host) else 'CHECK IP'
        label(c, bx1 - 10, (by0 + by1) // 2, valid_tag, 10, '#8d8b85' if private_host(host) else ACCENT, True, 'e', MONO)

    def _animate(self):
        self._phase = (self._phase + 0.016) % 1.0
        if not self.busy:
            self._draw_ticket()
        self.anim_timer = self.root.after(55, self._animate)

    def refresh(self):
        current = wifi()
        if current and self.entry.get() == self.suggested and current != self.suggested:
            self.entry.delete(0, 'end')
            self.entry.insert(0, current)
            self.suggested = current
            self._sync_readout()
        self.timer = self.root.after(3000, self.refresh)

    def start(self):
        if self.busy:
            return
        try:
            self.host = self.entry.get().strip()
            if not private_host(self.host):
                raise ValueError('Enter the private IPv4 address of your laptop on the hotspot.')
            scope = wifi_scope(self.host)
            if self.share.get() and not scope:
                raise ValueError('Choose the current laptop Wi-Fi address to share with the hotspot.')
            # Reserve the address before asking for approval.
            self.server = Server((self.host, PORT), Peer, token=generate_token(), bind_and_activate=False)
            self.server.server_bind()
            self.busy = True
            if not self.share.get():
                self.root.quit()
                return
            self.session = Session(scope)
            self.session.authorize()
            self.root.withdraw()
            self.wait = tk.Toplevel(self.root)
            self.wait.title('Hermes · Wi-Fi access')
            self.wait.configure(bg='#000000')
            self.wait.resizable(False, False)
            self.wait.protocol('WM_DELETE_WINDOW', self.cancel)
            w_outer = make_bezel(self.wait, pad=6, inner_bg=SIDE)
            w_outer.configure(width=392, height=196)
            w_outer.pack()
            wbox = tk.Frame(w_outer.inner, bg=SIDE, padx=24, pady=20)
            wbox.pack(fill='both', expand=True)
            tk.Label(wbox, bg=SIDE, fg='#f1eee7', font=mono(12, True), text='APPROVE IN SYSTEM TERMINAL').pack(anchor='w')
            tk.Label(
                wbox, bg=SIDE, fg='#9e9c96', font=mono(11), justify='left',
                text=f'{scope[1]}  ->  {self.host}  ·  TCP {PORT}\nOnly while this session is running.',
            ).pack(anchor='w', pady=(10, 16))
            tk.Button(
                wbox, text='CANCEL', command=self.cancel,
                bg='#2e2e2e', fg='#f1eee7', activebackground='#3e3e3e', activeforeground='#f1eee7',
                relief='flat', bd=0, highlightthickness=1, highlightbackground='#444444',
                font=mono(11, True), pady=8, cursor='hand2',
            ).pack(fill='x')
            self.poll_timer = self.root.after(400, self.poll)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self.cancel()
            messagebox.showerror('Hermes', str(exc), parent=self.root)

    def poll(self):
        self.poll_timer = None
        try:
            if self.session.ready():
                self.root.quit()
                return
            self.poll_timer = self.root.after(500, self.poll)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            self.cancel()
            messagebox.showerror('Hermes', str(exc), parent=self.root)

    def cancel(self):
        if self.poll_timer:
            self.root.after_cancel(self.poll_timer)
            self.poll_timer = None
        if hasattr(self, 'wait') and self.wait.winfo_exists():
            self.wait.destroy()
        self.cleanup()
        self.busy = False
        self.root.deiconify()

    def cleanup(self):
        try:
            if self.server:
                self.server.server_close()
                self.server = None
        finally:
            if self.session:
                self.session.close()
                self.session = None

    def run(self):
        try:
            self.root.protocol('WM_DELETE_WINDOW', self.root.quit)
            self.root.mainloop()
            for timer_name in ('timer', 'anim_timer', 'poll_timer'):
                tid = getattr(self, timer_name, None)
                if tid:
                    try:
                        self.root.after_cancel(tid)
                    except tk.TclError:
                        pass
                    setattr(self, timer_name, None)
            if hasattr(self.root, 'hermes_refresh'):
                try:
                    self.root.after_cancel(self.root.hermes_refresh)
                except tk.TclError:
                    pass
            self.root.destroy()
            if not self.server or (self.session and not self.session.started):
                return
            self.server.server_activate()
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
            try:
                Client(self.host, hosting=True, token=self.server.token)
            finally:
                self.server.shutdown()
        finally:
            self.cleanup()


if __name__ == '__main__':
    try:
        Launcher().run()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        messagebox.showerror('Hermes', str(exc))
