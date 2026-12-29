"""Editorial Paper/Charcoal/OLED desktop chat. All drawing and Tk events run on the main thread."""
from collections import defaultdict, deque
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import tkinter as tk
from tkinter import font, messagebox
from PIL import Image, ImageDraw, ImageTk

import identity
from invite import invite_url, qr_image
from protocol import APP_NAME, net, valid_token

# Exact required exported palette tokens (Paper editorial default).
SIDE, BG, FIELD = '#232323', '#f1eee7', '#ffffff'
INK, DIM, ACCENT = '#232323', '#5b5a56', '#ff9100'
LINE, SELECT = '#d8d4cb', '#2e2e2e'
PALETTE = [('#2e2e2e', '#f1eee7'), ('#3c3a35', '#f1eee7'), ('#262624', '#d8d4cb'),
           ('#47443e', '#f1eee7'), ('#33312d', '#f1eee7')]
FAMILY = 'Noto Sans'
MONO = 'Monospace'

THEMES = {
    'paper': {
        'label': 'Paper',
        'side': '#232323',
        'side_field': '#1a1a1a',
        'side_ink': '#f1eee7',
        'side_dim': '#9e9c96',
        'side_line': '#383838',
        'side_select': '#303030',
        'top_bar': '#1e1e1e',
        'top_border': '#343434',
        'bg': '#f1eee7',
        'field': '#ffffff',
        'field_hover': '#f8f6f1',
        'ink': '#232323',
        'dim': '#5b5a56',
        'line': '#d8d4cb',
        'line_strong': '#bdb8ad',
        'accent': '#ff9100',
        'mine_bg': '#232323',
        'mine_fg': '#f1eee7',
        'mine_dim': '#b0ada5',
        'other_bg': '#ffffff',
        'other_fg': '#232323',
        'other_dim': '#5b5a56',
        'other_border': '#d8d4cb',
        'dot': '#d3cec2',
        'cta_bg': '#232323',
        'cta_fg': '#f1eee7',
        'cta_active': '#000000',
        'ghost_bg': '#dedede',
        'ghost_fg': '#232323',
        'file_bg': '#1a1a1a',
        'file_fg': '#f1eee7',
        'file_dim': '#9e9c96',
        'select_bg': '#dedede',
        'select_fg': '#232323',
        'qr_pad': '#f1eee7',
    },
    'charcoal': {
        'label': 'Charcoal',
        'side': '#232323',
        'side_field': '#1a1a1a',
        'side_ink': '#f1eee7',
        'side_dim': '#9e9c96',
        'side_line': '#383838',
        'side_select': '#323232',
        'top_bar': '#1e1e1e',
        'top_border': '#343434',
        'bg': '#191919',
        'field': '#232323',
        'field_hover': '#2b2b2b',
        'ink': '#f1eee7',
        'dim': '#9c9a94',
        'line': '#303030',
        'line_strong': '#474747',
        'accent': '#ff9100',
        'mine_bg': '#f1eee7',
        'mine_fg': '#232323',
        'mine_dim': '#5b5a56',
        'other_bg': '#232323',
        'other_fg': '#f1eee7',
        'other_dim': '#9c9a94',
        'other_border': '#363636',
        'dot': '#2c2c2c',
        'cta_bg': '#f1eee7',
        'cta_fg': '#232323',
        'cta_active': '#ffffff',
        'ghost_bg': '#2e2e2e',
        'ghost_fg': '#f1eee7',
        'file_bg': '#141414',
        'file_fg': '#f1eee7',
        'file_dim': '#9e9c96',
        'select_bg': '#383838',
        'select_fg': '#f1eee7',
        'qr_pad': '#f1eee7',
    },
    'oled': {
        'label': 'OLED',
        'side': '#0e0e0e',
        'side_field': '#161616',
        'side_ink': '#f1eee7',
        'side_dim': '#8e8c86',
        'side_line': '#262626',
        'side_select': '#222222',
        'top_bar': '#080808',
        'top_border': '#242424',
        'bg': '#000000',
        'field': '#0e0e0e',
        'field_hover': '#161616',
        'ink': '#f1eee7',
        'dim': '#918f89',
        'line': '#242424',
        'line_strong': '#3c3c3c',
        'accent': '#ff9100',
        'mine_bg': '#f1eee7',
        'mine_fg': '#191919',
        'mine_dim': '#5b5a56',
        'other_bg': '#0e0e0e',
        'other_fg': '#f1eee7',
        'other_dim': '#918f89',
        'other_border': '#262626',
        'dot': '#1f1f1f',
        'cta_bg': '#f1eee7',
        'cta_fg': '#191919',
        'cta_active': '#ffffff',
        'ghost_bg': '#1c1c1c',
        'ghost_fg': '#f1eee7',
        'file_bg': '#141414',
        'file_fg': '#f1eee7',
        'file_dim': '#918f89',
        'select_bg': '#292929',
        'select_fg': '#f1eee7',
        'qr_pad': '#f1eee7',
    },
}

_THEME_FILE = Path.home() / '.config' / 'hermes' / 'ui.json'
_active_theme = None


def get_theme():
    global _active_theme
    if _active_theme in THEMES:
        return _active_theme
    try:
        data = json.loads(_THEME_FILE.read_text())
        if data.get('theme') in THEMES:
            _active_theme = data['theme']
            return _active_theme
    except (OSError, ValueError, TypeError):
        pass
    _active_theme = 'paper'
    return _active_theme


def set_theme(name):
    global _active_theme
    if name not in THEMES:
        return get_theme()
    _active_theme = name
    try:
        _THEME_FILE.parent.mkdir(parents=True, exist_ok=True)
        _THEME_FILE.write_text(json.dumps({'theme': name}))
    except OSError:
        pass
    return _active_theme


def face(size, bold=False):
    return (FAMILY, -size, 'bold' if bold else 'normal')


def mono(size, bold=False):
    return (MONO, -size, 'bold' if bold else 'normal')


def label(c, x, y, value, size=14, color=INK, bold=False, anchor='w', font_family=None, **kw):
    fnt = (font_family, -size, 'bold' if bold else 'normal') if font_family else face(size, bold)
    return c.create_text(x, y, text=value, font=fnt, fill=color, anchor=anchor, **kw)


def canvas(parent, color=SIDE, **kw):
    return tk.Canvas(parent, bg=color, highlightthickness=0, bd=0, **kw)


def clear(c):
    c.delete('all')
    c.images = []


def picture(c, x, y, image):
    c.images.append(image)
    return c.create_image(x, y, image=image, anchor='nw')


def make_bezel(parent, pad=6, inner_bg=SIDE):
    """Wrap content in a 4x4 dithered charcoal bezel canvas."""
    outer = tk.Canvas(parent, bg='#000000', highlightthickness=0, bd=0)
    inner = tk.Frame(outer, bg=inner_bg, highlightthickness=1, highlightbackground='#383838')
    outer.inner = inner
    outer._bezel_img = None
    outer._bezel_size = (0, 0)

    def paint(event=None):
        w = outer.winfo_width()
        h = outer.winfo_height()
        if w < 12 or h < 12:
            return
        if outer._bezel_size != (w, h):
            outer._bezel_size = (w, h)
            outer._bezel_img = ImageTk.PhotoImage(
                identity.dither_bezel(w, h, bg='#000000', dot='#303030', cell=2),
                master=outer.winfo_toplevel(),
            )
            outer.delete('bezel')
            outer.create_image(0, 0, image=outer._bezel_img, anchor='nw', tags='bezel')
            outer.tag_lower('bezel')
        inner.place(x=pad, y=pad, width=max(1, w - 2 * pad), height=max(1, h - 2 * pad))

    outer.bind('<Configure>', paint)
    return outer


@lru_cache(240)
def shape(root, w, h, r, color, icon=None, stroke=INK, outline=None):
    # Render curves at triple resolution for crisp edges in Tk.
    im = Image.new('RGBA', (w * 3, h * 3))
    d = ImageDraw.Draw(im)
    if color or outline:
        d.rounded_rectangle(
            (0 if not outline else 1, 0 if not outline else 1,
             w * 3 - (1 if not outline else 2), h * 3 - (1 if not outline else 2)),
            r * 3,
            fill=color,
            outline=outline,
            width=3 if outline else 0,
        )
    if icon:
        def box(*coords):
            return tuple(round((v + (w if i % 2 == 0 else h) / 2 - 12) * 3) for i, v in enumerate(coords))

        def path(*coords):
            d.line(box(*coords), fill=stroke, width=5, joint='curve')

        def circle(*coords):
            d.ellipse(box(*coords), outline=stroke, width=5)

        if icon == 'search':
            circle(4, 4, 16, 16)
            path(15, 15, 20, 20)
        elif icon == 'group':
            circle(5, 5, 13, 13)
            d.arc(box(2, 14, 16, 25), 180, 360, fill=stroke, width=5)
            d.arc(box(11, 5, 18, 13), 285, 75, fill=stroke, width=5)
            d.arc(box(9, 14, 21, 25), 280, 360, fill=stroke, width=5)
        elif icon == 'send':
            d.polygon(box(3, 4, 21, 12, 3, 20, 6, 13, 15, 12, 6, 11), fill=stroke)
        elif icon == 'clip':
            path(9, 12, 15, 6, 17, 6, 18, 7, 18, 9, 9, 18, 6, 18, 4, 16, 4, 13, 15, 2)
            path(15, 2, 19, 2, 22, 5, 22, 9, 11, 20, 8, 22, 5, 22, 2, 20, 1, 17)
        elif icon == 'exit':
            path(10, 4, 4, 4, 4, 20, 10, 20)
            path(9, 12, 20, 12)
            path(16, 8, 20, 12, 16, 16)
        elif icon == 'file':
            path(6, 3, 14, 3, 19, 8, 19, 21, 6, 21, 6, 3)
            path(14, 3, 14, 8, 19, 8)
            path(9, 13, 16, 13)
            path(9, 17, 14, 17)
        elif icon == 'qr':
            d.rectangle(box(4, 4, 10, 10), outline=stroke, width=4)
            d.rectangle(box(14, 4, 20, 10), outline=stroke, width=4)
            d.rectangle(box(4, 14, 10, 20), outline=stroke, width=4)
            d.rectangle(box(14, 14, 17, 17), fill=stroke)
            d.rectangle(box(17, 17, 20, 20), fill=stroke)
        elif icon == 'close':
            path(6, 6, 18, 18)
            path(18, 6, 6, 18)
    return ImageTk.PhotoImage(im.resize((w, h), Image.Resampling.LANCZOS), master=root)


def tile(c, x, y, w, h, r, color, icon=None, stroke=INK, outline=None):
    if h > 150 and not icon and not outline:
        end = shape(c.winfo_toplevel(), w, 2 * r, r, color)
        picture(c, x, y, end)
        picture(c, x, y + h - 2 * r, end)
        c.create_rectangle(x, y + r, x + w, y + h - r, fill=color, outline='')
    elif h > 150 and not icon and outline:
        # Clean hairline bordered rectangle for tall message bubbles.
        c.create_rectangle(x, y, x + w, y + h, fill=color, outline=outline, width=1)
    else:
        picture(c, x, y, shape(c.winfo_toplevel(), w, h, r, color, icon, stroke, outline))


def avatar(c, x, y, name, online=False, ring_bg=None):
    r_bg = ring_bg or c['bg']
    if name == 'ALL':
        tile(c, x, y, 40, 40, 6, '#1a1a1a', 'group', '#f1eee7', outline='#3d3d3d')
        return
    bg, fg = PALETTE[sum(map(ord, name)) % len(PALETTE)]
    tile(c, x, y, 40, 40, 6, bg, outline='#464440')
    initials = ''.join(p[0] for p in name.split()[:2]).upper() or '?'
    label(c, x + 20, y + 20, initials, 14, fg, True, 'center', MONO)
    if online:
        tile(c, x + 31, y + 31, 11, 11, 5, r_bg)
        tile(c, x + 33, y + 33, 7, 7, 3, ACCENT)


def button(c, x, y, w, h, fn):
    hit = c.create_rectangle(x, y, x + w, y + h, fill='', outline='')
    c.tag_bind(hit, '<Enter>', lambda e: c.config(cursor='hand2'))
    c.tag_bind(hit, '<Leave>', lambda e: c.config(cursor=''))
    c.tag_bind(hit, '<Button-1>', lambda e: fn())
    return hit


def field(c, bg, placeholder, size=14, fg=INK, dim=DIM, select_bg='#dedede', select_fg=INK, font_family=None):
    fnt = (font_family, -size) if font_family else face(size)
    entry = tk.Entry(
        c, relief='flat', bg=bg, fg=fg, insertbackground=ACCENT,
        selectbackground=select_bg, selectforeground=select_fg,
        font=fnt, highlightthickness=0,
    )
    hint = tk.Label(c, text=placeholder, font=fnt, fg=dim, bg=bg, bd=0, cursor='xterm')
    value = tk.StringVar(master=c)
    entry.configure(textvariable=value)
    entry.value = value
    entry.hint = hint

    def update(*args):
        if value.get():
            hint.place_forget()
        else:
            hint.place(in_=entry, x=2, rely=0.5, anchor='w')

    hint.bind('<Button-1>', lambda e: entry.focus_set())
    value.trace_add('write', update)
    update()
    return entry


class LoginWindow:
    def __init__(self, gui, unused=None):
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        identity.install(self.root)
        self.root.resizable(False, False)
        self.root.configure(bg='#000000')
        self.login = None
        self.token = ''
        ask_token = not getattr(gui, 'hosting', False) and not getattr(gui, 'token', '')
        body_h = 310 if ask_token else 230
        hdr_h = 128
        total_w = 424
        total_h = hdr_h + body_h + 26

        outer = make_bezel(self.root, pad=6, inner_bg=SIDE)
        outer.configure(width=total_w + 12, height=total_h + 12)
        outer.pack()

        c = canvas(outer.inner, color=BG, width=total_w, height=total_h)
        c.pack(fill='both', expand=True)
        clear(c)

        # Charcoal header band with subtle concentric monochrome dot spiral.
        c.create_rectangle(0, 0, total_w, hdr_h, fill=SIDE, outline='')
        picture(c, 0, 0, ImageTk.PhotoImage(
            identity.spiral_backdrop(total_w, hdr_h, bg=SIDE, dot='#464540', accent=ACCENT),
            master=self.root,
        ))
        picture(c, 28, 28, self.root.mark)
        picture(c, 74, 31, self.root.lettering)
        label(c, 28, 78, 'Join local room.', 24, '#f1eee7', True)
        label(c, 28, 105, 'PORT 8890  ·  DIRECT LAN', 11, '#9e9c96', False, 'w', MONO)
        tile(c, total_w - 36, 30, 8, 8, 4, ACCENT)

        # Warm paper form surface.
        c.create_rectangle(0, hdr_h, total_w, total_h, fill=BG, outline='')
        c.create_line(0, hdr_h, total_w, hdr_h, fill='#383838')

        # Subtle monochrome dot grid on paper form.
        picture(c, 0, hdr_h + 1, ImageTk.PhotoImage(
            identity.sky(total_w, body_h - 1, bg=BG, dot='#dcd7cc', step=20),
            master=self.root,
        ))

        y = hdr_h + 28
        label(c, 28, y, 'DISPLAY NAME', 11, DIM, True, 'w', MONO)
        tile(c, 28, y + 14, total_w - 56, 46, 6, FIELD, outline=LINE)
        self.entry = field(c, FIELD, 'Your name', 14, INK, DIM)
        self.entry.place(x=42, y=y + 22, width=total_w - 84, height=30)

        self.code_entry = None
        if ask_token:
            y2 = y + 80
            label(c, 28, y2, 'ROOM CODE (OPTIONAL)', 11, DIM, True, 'w', MONO)
            tile(c, 28, y2 + 14, total_w - 56, 46, 6, FIELD, outline=LINE)
            self.code_entry = field(c, FIELD, 'Shown on host laptop', 14, INK, DIM, font_family=MONO)
            self.code_entry.place(x=42, y=y2 + 22, width=total_w - 84, height=30)
            self.code_entry.bind('<Return>', self.get_login_event)
            btn_y = y2 + 82
        else:
            btn_y = y + 82

        # Split-pill style primary button with pinched visual divider and #ff9100 status dot.
        btn_w = total_w - 56
        split_x = 28 + int(btn_w * 0.44)
        tile(c, 28, btn_y, int(btn_w * 0.44) - 2, 46, 7, SIDE)
        c.create_rectangle(split_x - 4, btn_y + 11, split_x + 4, btn_y + 35, fill=SIDE, outline='')
        tile(c, split_x + 2, btn_y, btn_w - int(btn_w * 0.44) - 2, 46, 7, SIDE)
        c.create_oval(split_x - 3, btn_y + 7, split_x + 3, btn_y + 13, fill=BG, outline='')
        c.create_oval(split_x - 3, btn_y + 33, split_x + 3, btn_y + 39, fill=BG, outline='')
        label(c, 28 + int(btn_w * 0.22), btn_y + 23, 'JOIN', 12, '#f1eee7', True, 'center', MONO)
        label(c, split_x + 2 + (btn_w - int(btn_w * 0.44)) // 2 - 4, btn_y + 23, 'CHAT', 12, '#f1eee7', True, 'center', MONO)
        tile(c, 28 + btn_w - 14, btn_y + 9, 6, 6, 3, ACCENT)
        button(c, 28, btn_y, btn_w, 46, self.get_login_event)

        # Bottom chrome strip.
        foot_y = total_h - 26
        c.create_rectangle(0, foot_y, total_w, total_h, fill='#1e1e1e', outline='')
        label(c, 16, foot_y + 13, 'wlan0  ·  unencrypted local Wi-Fi', 11, '#8c8a84', False, 'w', MONO)
        label(c, total_w - 16, foot_y + 13, '10 MiB max', 11, '#8c8a84', False, 'e', MONO)

        self.entry.bind('<Return>', self.get_login_event)
        self.root.protocol('WM_DELETE_WINDOW', self.root.quit)
        self.entry.focus_set()
        self.run()

    def get_login_event(self, event=None):
        name = self.entry.get().strip()
        if not (name and name != 'ALL' and ';' not in name and len(name.encode()) <= 64):
            messagebox.showwarning(APP_NAME, 'Choose a short name without semicolons. ALL is reserved.')
            return
        token = self.code_entry.get().strip().upper() if self.code_entry else ''
        if token and not valid_token(token):
            messagebox.showwarning(APP_NAME, 'Room code can contain only letters, digits, - and _.')
            return
        self.login = name
        self.token = token
        self.root.quit()

    def run(self):
        self.root.mainloop()
        shape.cache_clear()
        self.root.destroy()


class ChatWindow:
    def __init__(self, gui, unused=None):
        self.gui = gui
        self.login = gui.login_window.login
        self.theme_name = get_theme()
        self.root = r = tk.Tk()
        r.hermes_theme = self.theme_name
        r.title(f'{APP_NAME}  ·  {self.login}')
        identity.install(r)
        r.geometry('1080x710')
        r.minsize(780, 520)
        t = THEMES[self.theme_name]
        r.config(bg=t['top_border'])
        r.protocol('WM_DELETE_WINDOW', self.close)
        r.columnconfigure(1, weight=1)
        r.rowconfigure(2, weight=1)

        self.invite_window = None
        self.target = 'ALL'
        self.people = []
        self.connected = True
        self.reconnecting = False
        self.status_flash = ''
        self._flash_timer = None
        self.history = defaultdict(lambda: deque(maxlen=250))
        self.unread = defaultdict(int)
        self.drafts = {}
        self.sky_size = None
        self.sky_theme = None

        # Top editorial chrome strip with Paper / Charcoal / OLED switcher.
        self.topbar = tk.Frame(r, bg=t['top_bar'], height=40)
        self.topbar.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 1))
        self.topbar.grid_propagate(False)

        self.top_left = tk.Frame(self.topbar, bg=t['top_bar'])
        self.top_left.pack(side='left', padx=14, fill='y')
        self.top_mark = tk.Label(self.top_left, image=r.mark, bg=t['top_bar'], bd=0)
        self.top_mark.pack(side='left', padx=(0, 8))
        self.top_brand = tk.Label(self.top_left, text='HERMES TCP', bg=t['top_bar'], fg='#f1eee7', font=mono(12, True))
        self.top_brand.pack(side='left')
        self.top_dot = tk.Canvas(self.top_left, width=10, height=10, bg=t['top_bar'], highlightthickness=0, bd=0)
        self.top_dot.pack(side='left', padx=(12, 6))
        self.top_dot_id = self.top_dot.create_oval(2, 2, 8, 8, fill=ACCENT, outline='')
        self.top_host = tk.Label(
            self.top_left,
            text=f"{'HOSTING' if gui.hosting else 'CONNECTED'}  ·  {gui.host}:8890",
            bg=t['top_bar'], fg='#9e9c96', font=mono(11),
        )
        self.top_host.pack(side='left')

        self.top_right = tk.Frame(self.topbar, bg=t['top_bar'])
        self.top_right.pack(side='right', padx=12, fill='y')

        self.mode_wrap = tk.Frame(self.top_right, bg='#161616', padx=2, pady=2, highlightthickness=1, highlightbackground='#343434')
        self.mode_wrap.pack(side='left', pady=6, padx=(0, 10))
        self.mode_buttons = {}
        for mode_key in ('paper', 'charcoal', 'oled'):
            btn = tk.Button(
                self.mode_wrap,
                text=THEMES[mode_key]['label'].upper(),
                command=lambda k=mode_key: self.switch_theme(k),
                relief='flat', bd=0, highlightthickness=0,
                font=mono(10, True), padx=8, pady=3, cursor='hand2',
            )
            btn.pack(side='left', padx=1)
            self.mode_buttons[mode_key] = btn

        self.stop_button = None
        if gui.hosting:
            self.top_qr_btn = tk.Button(
                self.top_right, text='SHOW QR', command=self.show_invite,
                bg='#f1eee7', fg='#232323', activebackground='#ffffff', activeforeground='#232323',
                relief='flat', bd=0, highlightthickness=0, font=mono(10, True), padx=10, pady=4, cursor='hand2',
            )
            self.top_qr_btn.pack(side='left', pady=6, padx=(0, 6))
            self.stop_button = tk.Button(
                self.top_right, text='STOP SERVER', command=self.close,
                bg='#1a1a1a', fg='#f1eee7', activebackground='#303030', activeforeground='#ff9100',
                relief='flat', bd=0, highlightthickness=1, highlightbackground='#424242',
                font=mono(10, True), padx=10, pady=3, cursor='hand2',
            )
            self.stop_button.pack(side='left', pady=6)

        # Left sidebar (charcoal editorial column).
        self.side = side = tk.Frame(r, bg=t['side'], width=272)
        side.grid(row=1, column=0, rowspan=3, sticky='ns', padx=(0, 1))
        side.pack_propagate(False)

        self.top = canvas(side, color=t['side'], width=272, height=62)
        self.top.pack(fill='x')
        self.search = field(
            self.top, t['side_field'], 'Search peers...', 12,
            fg=t['side_ink'], dim=t['side_dim'],
            select_bg=t['side_select'], select_fg=t['side_ink'], font_family=MONO,
        )
        self.search.place(x=40, y=17, width=212, height=28)
        self.search.value.trace_add('write', lambda *a: self.rows())

        self.profile = canvas(side, color=t['side'], width=272, height=96)
        self.profile.pack(side='bottom', fill='x')

        self.list = canvas(side, color=t['side'], width=272, height=1)
        self.list.pack(fill='both', expand=True)

        # Main conversation pane (Paper / Charcoal / OLED).
        self.header = canvas(r, color=t['bg'], height=68, width=1)
        self.header.grid(row=1, column=1, sticky='ew', pady=(0, 1))

        self.chat = canvas(r, color=t['bg'], width=1, height=1)
        self.chat.grid(row=2, column=1, sticky='nsew')

        self.bar = canvas(r, color=t['bg'], height=74, width=1)
        self.bar.grid(row=3, column=1, sticky='ew')

        self.entry = field(
            self.bar, t['field'], 'Message Group chat...', 14,
            fg=t['ink'], dim=t['dim'], select_bg=t['select_bg'], select_fg=t['select_fg'],
        )
        self.entry.bind('<Return>', self.send_entry_event)
        self.entry.focus_set()

        self.chat.bind('<Configure>', lambda e: self.draw())
        self.bar.bind('<Configure>', lambda e: self.composer())
        self.header.bind('<Configure>', lambda e: self.heading())

        for c in (self.list, self.chat):
            c.configure(yscrollincrement=4)
            for key in ('<Button-4>', '<Button-5>', '<MouseWheel>'):
                c.bind(key, self.scroll)

        r.bind('<Control-f>', lambda e: self.search.focus_set())
        r.bind('<Control-o>', lambda e: self.attach())

        self._paint_search()
        self._update_mode_buttons()
        self.rows()
        if self.gui.hosting:
            r.after(250, self.show_invite)

    def _theme(self):
        return THEMES[self.theme_name]

    def _paint_search(self):
        t = self._theme()
        c = self.top
        c.configure(bg=t['side'])
        clear(c)
        tile(c, 12, 12, 248, 38, 5, t['side_field'], outline=t['side_line'])
        tile(c, 20, 21, 18, 18, 0, None, 'search', t['side_dim'])
        self.search.configure(bg=t['side_field'], fg=t['side_ink'], selectbackground=t['side_select'], selectforeground=t['side_ink'])
        self.search.hint.configure(bg=t['side_field'], fg=t['side_dim'])

    def _update_mode_buttons(self):
        for k, btn in self.mode_buttons.items():
            if k == self.theme_name:
                btn.configure(bg='#f1eee7', fg='#232323', activebackground='#f1eee7', activeforeground='#232323')
            else:
                btn.configure(bg='#161616', fg='#8f8d88', activebackground='#262626', activeforeground='#f1eee7')

    def switch_theme(self, name):
        if name not in THEMES or name == self.theme_name:
            return
        self.theme_name = set_theme(name)
        self.root.hermes_theme = self.theme_name
        t = self._theme()
        self.root.configure(bg=t['line'])
        self.topbar.configure(bg=t['top_bar'])
        self.top_left.configure(bg=t['top_bar'])
        self.top_right.configure(bg=t['top_bar'])
        self.top_mark.configure(bg=t['top_bar'])
        self.top_brand.configure(bg=t['top_bar'])
        self.top_dot.configure(bg=t['top_bar'])
        self.top_host.configure(bg=t['top_bar'])
        self.side.configure(bg=t['side'])
        self.list.configure(bg=t['side'])
        self.profile.configure(bg=t['side'])
        self.header.configure(bg=t['bg'])
        self.chat.configure(bg=t['bg'])
        self.bar.configure(bg=t['bg'])
        self.entry.configure(
            bg=t['field'], fg=t['ink'], insertbackground=ACCENT,
            selectbackground=t['select_bg'], selectforeground=t['select_fg'],
        )
        self.entry.hint.configure(bg=t['field'], fg=t['dim'])
        self.sky_size = None
        self._paint_search()
        self._update_mode_buttons()
        self.rows()
        self.heading()
        self.composer()
        self.draw()

    def show_invite(self):
        if not self.connected or not self.gui.hosting:
            return
        if self.invite_window and self.invite_window.winfo_exists():
            self.invite_window.lift()
            return
        token = getattr(self.gui, 'token', '')
        try:
            image = qr_image(self.gui.host, token)
            url = invite_url(self.gui.host, token)
        except (OSError, ValueError, subprocess.SubprocessError):
            messagebox.showinfo(APP_NAME, 'QR unavailable. Enter ' + self.gui.host + ' in Hermes on your phone.')
            return

        self.invite_window = w = tk.Toplevel(self.root)
        w.title('Hermes · Join via QR')
        w.transient(self.root)
        w.resizable(False, False)
        w.configure(bg='#000000')

        outer = make_bezel(w, pad=6, inner_bg=SIDE)
        outer.configure(width=384, height=530)
        outer.pack()

        box = tk.Frame(outer.inner, bg=SIDE, padx=24, pady=20)
        box.pack(fill='both', expand=True)

        hdr = tk.Frame(box, bg=SIDE)
        hdr.pack(fill='x')
        title_col = tk.Frame(hdr, bg=SIDE)
        title_col.pack(side='left', fill='x', expand=True)
        tk.Label(title_col, text='JOIN VIA QR', bg=SIDE, fg='#f1eee7', font=mono(13, True), anchor='w').pack(anchor='w')
        tk.Label(title_col, text='Scan on Android or open LAN URL', bg=SIDE, fg='#9e9c96', font=mono(11), anchor='w').pack(anchor='w', pady=(2, 0))
        close_btn = tk.Button(
            hdr, text='X', command=w.destroy, bg='#303030', fg='#f1eee7',
            activebackground='#444444', activeforeground='#f1eee7',
            relief='flat', bd=0, highlightthickness=0, font=mono(12, True), width=3, pady=4, cursor='hand2',
        )
        close_btn.pack(side='right', anchor='n')

        # Warm paper mat around real generated QR code.
        qr_mat = tk.Frame(box, bg='#f1eee7', padx=16, pady=16, highlightthickness=1, highlightbackground='#3a3a3a')
        qr_mat.pack(pady=(16, 14))
        w.code = ImageTk.PhotoImage(image, master=w)
        tk.Label(qr_mat, image=w.code, bd=0, bg='#f1eee7').pack()

        # Host & optional room code readouts.
        host_row = tk.Frame(box, bg='#1a1a1a', padx=10, pady=7, highlightthickness=1, highlightbackground='#383838')
        host_row.pack(fill='x', pady=(0, 6))
        tk.Label(host_row, text=f'hermes://join/{self.gui.host}:8890', bg='#1a1a1a', fg='#f1eee7', font=mono(11), anchor='w').pack(side='left')
        tk.Label(host_row, text='TCP', bg='#1a1a1a', fg=ACCENT, font=mono(10, True)).pack(side='right')

        if token:
            tok_row = tk.Frame(box, bg='#1a1a1a', padx=10, pady=6, highlightthickness=1, highlightbackground='#383838')
            tok_row.pack(fill='x', pady=(0, 6))
            tk.Label(tok_row, text=f'ROOM CODE  ·  {token}', bg='#1a1a1a', fg=ACCENT, font=mono(11, True)).pack(side='left')

        url_row = tk.Frame(box, bg='#1a1a1a', padx=10, pady=7, highlightthickness=1, highlightbackground='#383838')
        url_row.pack(fill='x', pady=(0, 14))
        tk.Label(url_row, text=url, bg='#1a1a1a', fg='#d8d4cb', font=mono(11), anchor='w').pack(side='left', fill='x', expand=True)

        actions = tk.Frame(box, bg=SIDE)
        actions.pack(fill='x')

        def copy_link():
            self.copy_text(url)
            copy_btn.config(text='COPIED')
            w.after(1400, lambda: copy_btn.winfo_exists() and copy_btn.config(text='COPY LINK'))

        copy_btn = tk.Button(
            actions, text='COPY LINK', command=copy_link, relief='flat', bd=0,
            highlightthickness=0, cursor='hand2', bg='#dedede', fg='#232323',
            activebackground='#ffffff', activeforeground='#232323', font=mono(11, True), pady=9,
        )
        copy_btn.pack(side='left', fill='x', expand=True, padx=(0, 8))
        tk.Button(
            actions, text='DONE', command=w.destroy, relief='flat', bd=0,
            highlightthickness=1, highlightbackground='#444444', cursor='hand2',
            bg='#2a2a2a', fg='#f1eee7', activebackground='#3a3a3a', activeforeground='#f1eee7',
            font=mono(11, True), pady=8,
        ).pack(side='left', fill='x', expand=True)

        w.bind('<Escape>', lambda e: w.destroy())
        w.update_idletasks()
        needed_h = box.winfo_reqheight() + 14
        outer.configure(height=max(500, needed_h))
        w.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - w.winfo_height()) // 2
        w.geometry(f'+{max(0, x)}+{max(0, y)}')

    def run(self):
        self.root.mainloop()
        shape.cache_clear()
        self.root.destroy()

    def scroll(self, event):
        c = event.widget
        c.yview_scroll(-12 if event.num == 4 or event.delta > 0 else 12, 'units')
        if c is self.chat:
            c.coords('sky', 0, c.canvasy(0))

    def close(self):
        self.gui.notify_server()
        self.root.quit()

    def active(self):
        return self.connected and (self.target == 'ALL' or self.target in self.people)

    def rows(self):
        t = self._theme()
        c = self.profile
        c.configure(bg=t['side'])
        clear(c)
        c.create_line(0, 0, 272, 0, fill=t['side_line'])
        label(c, 16, 18, '10 MiB max  ·  250 msg RAM', 10, t['side_dim'], False, 'w', MONO)
        c.create_line(0, 34, 272, 34, fill=t['side_line'])
        avatar(c, 14, 46, self.login, self.connected, ring_bg=t['side'])
        label(c, 64, 58, short(self.login, 16), 13, t['side_ink'], True, 'w', MONO)
        label(c, 64, 77, self.gui.host if self.connected else 'Disconnected', 11, t['side_dim'], False, 'w', MONO)
        tile(c, 228, 55, 22, 22, 0, None, 'exit', t['side_dim'])
        button(c, 220, 44, 40, 44, self.close)

        c = self.list
        c.configure(bg=t['side'])
        clear(c)
        query = self.search.get().strip().casefold()

        def row(name, y):
            title = 'Group chat' if name == 'ALL' else name
            if query and query not in title.casefold():
                return y
            is_active = self.target == name
            if is_active:
                tile(c, 10, y, 252, 58, 5, t['side_select'])
                c.create_rectangle(10, y + 12, 13, y + 46, fill=ACCENT, outline='')
            avatar(c, 20, y + 9, name, name in self.people, ring_bg=t['side_select'] if is_active else t['side'])
            label(c, 70, y + 20, short(title, 16), 13, t['side_ink'] if is_active else '#d8d4cb', is_active, 'w', MONO)
            preview = 'Online' if name in self.people else 'Offline'
            if name == 'ALL':
                preview = 'Everyone in this room'
            if self.history[name]:
                who, text, stamp, is_file = self.history[name][-1]
                prefix = 'You' if who == self.login else who
                preview = f'{prefix}: {text}'
            label(c, 70, y + 40, short(preview, 22), 11, t['side_dim'])
            if self.unread[name]:
                tile(c, 230, y + 19, 22, 20, 4, ACCENT)
                label(c, 241, y + 29, str(min(self.unread[name], 99)), 10, '#191919', True, 'center', MONO)
            elif is_active and name == 'ALL':
                tile(c, 244, y + 26, 6, 6, 3, ACCENT)
            button(c, 10, y, 252, 58, lambda n=name: self.select(n))
            return y + 61

        y = 6
        start_y = y
        y = row('ALL', y)
        offline = [n for n in self.history if n != 'ALL' and n not in self.people and self.history[n]]
        shown = y > start_y
        for section, names in [('Online', self.people), ('Offline', offline)]:
            if not names:
                continue
            visible = [n for n in names if (not query or query in n.casefold())]
            if not visible:
                continue
            label(c, 18, y + 20, f'{section.upper()}  /  {len(visible):02}', 10, t['side_dim'], True, 'w', MONO)
            y += 34
            for name in visible:
                y = row(name, y)
                shown = True
        if not shown and query:
            label(c, 18, 28, f'No peers match "{short(query, 18)}"', 11, t['side_dim'], False, 'w', MONO)
            y = 56
        c.configure(scrollregion=(0, 0, 272, y + 8))

    def heading(self):
        t = self._theme()
        c = self.header
        c.configure(bg=t['bg'])
        clear(c)
        w = c.winfo_width()
        if w < 120:
            return
        c.create_line(0, c.winfo_height() - 1, w, c.winfo_height() - 1, fill=t['line'])
        avatar(c, 22, 14, self.target, self.target in self.people, ring_bg=t['bg'])
        group = self.target == 'ALL'
        title = 'Group chat' if group else self.target
        label(c, 74, 24, short(title, 28), 16, t['ink'], True)
        status = f'{len(self.people) + 1} online  ·  desktop/gui.py' if group else 'Direct peer  ·  online'
        if self.status_flash:
            status = self.status_flash
        elif self.reconnecting:
            status = 'Reconnecting...'
        elif not self.active():
            status = 'Offline' if self.connected else 'Disconnected'
        label(c, 74, 46, status, 11, ACCENT if (self.status_flash or self.reconnecting) else t['dim'], False, 'w', MONO)
        if self.gui.hosting and self.connected:
            x = w - 126
            tile(c, x, 18, 102, 32, 5, t['ghost_bg'], outline=t['line'])
            label(c, x + 51, 34, 'SHOW QR', 10, t['ghost_fg'], True, 'center', MONO)
            button(c, x, 18, 102, 32, self.show_invite)
        else:
            label(c, w - 24, 34, 'PORT 8890', 11, t['dim'], False, 'e', MONO)
        self.top_dot.itemconfigure(
            self.top_dot_id,
            fill=ACCENT if self.connected else '#6b6a65',
        )

    def flash_status(self, text):
        self.status_flash = text
        if self._flash_timer:
            self.root.after_cancel(self._flash_timer)
        self.heading()

        def clear_flash():
            self.status_flash = ''
            self._flash_timer = None
            self.heading()

        self._flash_timer = self.root.after(1500, clear_flash)

    def copy_text(self, value):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.flash_status('Copied to clipboard')

    def composer(self):
        t = self._theme()
        c = self.bar
        c.configure(bg=t['bg'])
        clear(c)
        w = c.winfo_width()
        if w < 180:
            return
        c.create_line(0, 0, w, 0, fill=t['line'])

        # Attach button (hairline square).
        tile(c, 22, 15, 44, 44, 6, t['field'], 'clip', t['ink'], outline=t['line_strong'])
        button(c, 22, 15, 44, 44, self.attach)

        # Flat input field with hairline border.
        inp_w = max(80, w - 188)
        tile(c, 76, 15, inp_w, 44, 6, t['field'], outline=t['line_strong'])
        self.entry.place(x=90, y=23, width=inp_w - 28, height=28)
        self.entry.configure(
            state='normal' if self.active() else 'disabled',
            bg=t['field'], fg=t['ink'], disabledbackground=t['field'], disabledforeground=t['dim'],
        )
        self.entry.hint.configure(
            text=f"Message {'Group chat' if self.target == 'ALL' else self.target}...",
            bg=t['field'], fg=t['dim'],
        )

        # Solid editorial SEND button.
        btn_x = w - 102
        btn_bg = t['cta_bg'] if self.active() else t['line']
        btn_fg = t['cta_fg'] if self.active() else t['dim']
        tile(c, btn_x, 15, 80, 44, 6, btn_bg)
        label(c, btn_x + 28, 37, 'SEND', 11, btn_fg, True, 'center', MONO)
        tile(c, btn_x + 51, 28, 18, 18, 0, None, 'send', btn_fg)
        button(c, btn_x, 15, 80, 44, self.send_entry_event)

    def attach(self):
        if self.active() and self.people:
            self.gui.attach()
        elif self.connected:
            messagebox.showinfo(APP_NAME, 'Select a chat with someone online.')

    def select(self, name):
        self.drafts[self.target] = self.entry.get()
        self.target = name
        self.entry.value.set(self.drafts.get(name, ''))
        self.unread[name] = 0
        self.rows()
        self.heading()
        self.draw()
        self.composer()
        self.entry.focus_set()

    def update_login_list(self, names):
        self.people = sorted(n for n in names if n not in ('ALL', self.login))
        self.rows()
        self.heading()
        self.composer()

    def set_reconnecting(self, attempt=1):
        self.reconnecting = True
        self.connected = False
        self.rows()
        self.heading()
        self.composer()

    def set_reconnected(self):
        self.reconnecting = False
        self.connected = True
        self.flash_status('Reconnected')
        self.rows()
        self.composer()

    def disconnect(self):
        if self.invite_window and self.invite_window.winfo_exists():
            self.invite_window.destroy()
        self.reconnecting = False
        self.connected = False
        self.update_login_list([])

    def send_entry_event(self, event=None):
        text = self.entry.get().strip()
        if not self.active() or not text:
            return
        if not self.people:
            messagebox.showinfo(APP_NAME, 'Wait for someone else to join first.')
            return
        if len(text) > 4096:
            messagebox.showinfo(APP_NAME, 'Messages can contain up to 4,096 characters.')
            return
        if self.gui.send(net.MSG_TYPE_TEXT, self.target, text.encode()):
            self.entry.delete(0, 'end')
            self.add(self.login, self.target, text)

    def add(self, sender, target, text, file=False):
        room = target if sender == self.login or target == 'ALL' else sender
        self.history[room].append((sender, text[:4096], datetime.now().strftime('%H:%M'), file))
        if room != self.target:
            self.unread[room] += 1
        else:
            self.draw()
        self.rows()

    def draw(self):
        t = self._theme()
        c = self.chat
        c.configure(bg=t['bg'])
        clear(c)
        w, h = c.winfo_width(), c.winfo_height()
        if w < 200:
            return
        if self.sky_size != (w, h) or self.sky_theme != self.theme_name:
            self.sky_size = (w, h)
            self.sky_theme = self.theme_name
            self.sky = ImageTk.PhotoImage(
                identity.sky(w, h, bg=t['bg'], dot=t['dot'], step=20),
                master=self.root,
            )
        c.create_image(0, 0, image=self.sky, anchor='nw', tags='sky')
        messages = self.history[self.target]
        if not messages:
            mark = self.root.mark_dark if self.theme_name == 'paper' else self.root.mark_light
            picture(c, w // 2 - 22, h // 2 - 44, mark)
            label(c, w // 2, h // 2 + 12, 'Start the conversation', 15, t['ink'], True, 'center')
            label(c, w // 2, h // 2 + 34, f'PORT 8890  ·  {self.gui.host}', 11, t['dim'], False, 'center', MONO)
            c.config(scrollregion=(0, 0, w, h))
            return

        # Crisp editorial date divider.
        tile(c, w // 2 - 34, 18, 68, 22, 4, t['field'], outline=t['line'])
        label(c, w // 2, 29, 'TODAY', 10, t['dim'], True, 'center', MONO)
        y = 58
        max_text_w = max(160, int(w * 0.60))

        for sender, text, stamp, is_file in messages:
            mine = sender == self.login
            meta = f"{'you' if mine else short(sender, 22)}  ·  {stamp}"
            label(c, w - 28 if mine else 28, y + 6, meta, 11, t['dim'], False, 'e' if mine else 'w', MONO)
            y += 18

            if is_file:
                # Dark editorial file slot matching .desk-file-slot in hermes-desktop.html.
                item = label(c, 0, 0, text, 12, t['file_fg'], False, 'nw', font_family=MONO, width=max_text_w - 60)
                a, b, right, bottom = c.bbox(item)
                bw = max(right - a + 62, 210)
                bh = max(bottom - b + 24, 44)
                x = w - bw - 28 if mine else 28
                tile(c, int(x), y, int(bw), bh, 6, t['file_bg'], outline='#343434')
                tile(c, int(x) + 12, y + (bh - 20) // 2, 20, 20, 0, None, 'file', t['file_fg'])
                c.coords(item, x + 40, y + (bh - (bottom - b)) // 2)
                c.tag_raise(item)
                tile(c, int(x + bw) - 14, y + 8, 6, 6, 3, ACCENT)
            else:
                b_bg = t['mine_bg'] if mine else t['other_bg']
                b_fg = t['mine_fg'] if mine else t['other_fg']
                b_out = None if mine else t['other_border']
                item = label(c, 0, 0, text, 14, b_fg, False, 'nw', width=max_text_w - 28)
                a, b, right, bottom = c.bbox(item)
                bw = max(right - a + 32, 64)
                bh = bottom - b + 24
                x = w - bw - 28 if mine else 28
                tile(c, int(x), y, int(bw), bh, 7, b_bg, outline=b_out)
                c.coords(item, x + 16, y + 12)
                c.tag_raise(item)

            hit = c.create_rectangle(int(x), y, int(x + bw), y + bh, fill='', outline='')
            c.tag_raise(hit)

            def show_menu(event, msg_text=text, msg_sender=sender, is_group=(self.target == 'ALL')):
                menu = tk.Menu(
                    self.root, tearoff=0,
                    bg=t['side'], fg='#f1eee7',
                    activebackground=t['side_select'], activeforeground=ACCENT, bd=0,
                )
                menu.add_command(label='Copy message', command=lambda: self.copy_text(msg_text))
                if is_group:
                    menu.add_command(label='Copy sender', command=lambda: self.copy_text(msg_sender))
                try:
                    menu.tk_popup(event.x_root, event.y_root)
                finally:
                    menu.grab_release()

            c.tag_bind(hit, '<Button-3>', show_menu)
            c.tag_bind(hit, '<Double-Button-1>', lambda e, msg_text=text: self.copy_text(msg_text))
            y += bh + 16

        offset = max(0, h - y - 10)
        if offset:
            c.move('all', 0, offset)
        c.config(scrollregion=(0, 0, w, max(h, y + 10)))
        c.yview_moveto(1)
        c.coords('sky', 0, c.canvasy(0))


def short(text, n):
    return text if len(text) <= n else text[:n - 1] + '...'
