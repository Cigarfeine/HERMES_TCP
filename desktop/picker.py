"""Keyboard-accessible local file browser styled to match the Paper/Charcoal/OLED theme."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from gui import ACCENT, SIDE, THEMES, face, get_theme, make_bezel, mono
from protocol import LIMIT


class Picker:
    last = None

    def __init__(self, parent, title, initial=''):
        self.result = None
        self.saving = bool(initial)
        theme_name = getattr(parent, 'hermes_theme', get_theme())
        self.t = t = THEMES.get(theme_name, THEMES['paper'])

        self.win = w = tk.Toplevel(parent)
        w.title('Hermes')
        w.transient(parent)
        w.configure(bg='#000000')
        w.geometry('640x518')
        w.minsize(490, 410)

        outer = make_bezel(w, pad=6, inner_bg=t['bg'])
        outer.pack(fill='both', expand=True)
        body = outer.inner
        body.columnconfigure(0, weight=1)
        body.rowconfigure(2, weight=1)

        # Charcoal bezel header band.
        hdr = tk.Frame(body, bg=SIDE, padx=18, pady=14)
        hdr.grid(row=0, column=0, sticky='ew')
        hdr_top = tk.Frame(hdr, bg=SIDE)
        hdr_top.pack(fill='x')
        kind_txt = 'SAVE FILE' if self.saving else 'LOCAL FILE BROWSER'
        tk.Label(hdr_top, text=kind_txt, bg=SIDE, fg='#f1eee7', font=mono(12, True)).pack(side='left')
        if not self.saving:
            tk.Label(
                hdr_top, text='10 MiB MAX', bg='#323232', fg='#f1eee7',
                font=mono(10, True), padx=7, pady=2,
            ).pack(side='left', padx=(10, 0))
        tk.Button(
            hdr_top, text='X', command=w.destroy, bg='#2e2e2e', fg='#f1eee7',
            activebackground='#424242', activeforeground='#f1eee7',
            relief='flat', bd=0, highlightthickness=0, font=mono(11, True), width=3, pady=2, cursor='hand2',
        ).pack(side='right')
        tk.Label(
            hdr, text=title, fg='#9e9c96', bg=SIDE, font=mono(11),
            anchor='w', wraplength=560,
        ).pack(anchor='w', pady=(6, 0))

        # Navigation toolbar.
        nav = tk.Frame(body, bg=t['bg'], padx=16, pady=12)
        nav.grid(row=1, column=0, sticky='ew')

        def btn(box, text, cmd, primary=False):
            return tk.Button(
                box, text=text, command=cmd, relief='flat', bd=0,
                highlightthickness=0 if primary else 1,
                highlightbackground=t['line_strong'],
                font=mono(11, True), cursor='hand2', padx=12, pady=6,
                bg=t['cta_bg'] if primary else t['field'],
                fg=t['cta_fg'] if primary else t['ink'],
                activebackground=t['cta_active'] if primary else t['field_hover'],
                activeforeground=t['cta_fg'] if primary else t['ink'],
            )

        btn(nav, 'UP', lambda: self.visit(self.folder.parent)).pack(side='left')
        btn(nav, 'HOME', lambda: self.visit(Path.home())).pack(side='left', padx=6)

        def entry(box, fnt=None):
            return tk.Entry(
                box, relief='flat', highlightthickness=1,
                highlightbackground=t['line_strong'], highlightcolor=ACCENT,
                bg=t['field'], fg=t['ink'], insertbackground=ACCENT,
                selectbackground=t['select_bg'], selectforeground=t['select_fg'],
                font=fnt or mono(12),
            )

        self.location = entry(nav, mono(11))
        self.location.pack(side='left', expand=True, fill='x', ipady=5)
        self.location.bind('<Return>', lambda e: self.visit(Path(self.location.get()).expanduser()))

        # Treeview styled to match Paper / Charcoal / OLED palette.
        style = ttk.Style(w)
        style.theme_use('clam')
        style.configure(
            'Hermes.Treeview',
            background=t['field'], fieldbackground=t['field'], foreground=t['ink'],
            borderwidth=0, rowheight=30, font=mono(12),
            lightcolor=t['field'], darkcolor=t['field'],
        )
        style.map(
            'Hermes.Treeview',
            background=[('selected', t['mine_bg'])],
            foreground=[('selected', t['mine_fg'])],
        )
        style.configure(
            'Hermes.Treeview.Heading',
            background=t['bg'], foreground=t['dim'], font=mono(10, True),
            relief='flat', borderwidth=0, padding=6,
        )
        style.map('Hermes.Treeview.Heading', background=[('active', t['field_hover'])])
        style.configure(
            'Hermes.Vertical.TScrollbar',
            background=t['line_strong'], troughcolor=t['bg'], arrowcolor=t['dim'],
            bordercolor=t['bg'], lightcolor=t['line_strong'], darkcolor=t['line_strong'],
        )

        list_wrap = tk.Frame(body, bg=t['bg'], padx=16)
        list_wrap.grid(row=2, column=0, sticky='nsew')
        box = tk.Frame(list_wrap, bg=t['field'], highlightthickness=1, highlightbackground=t['line'])
        box.pack(fill='both', expand=True)

        tr = self.tree = ttk.Treeview(
            box, style='Hermes.Treeview',
            columns=('name', 'size'), show='headings', selectmode='browse', height=6,
        )
        tr.heading('name', text='NAME', anchor='w')
        tr.heading('size', text='SIZE', anchor='e')
        tr.column('size', width=116, anchor='e', stretch=False)
        tr.tag_configure('folder', foreground=ACCENT)
        tr.tag_configure('oversize', foreground=ACCENT)

        scroll = ttk.Scrollbar(box, style='Hermes.Vertical.TScrollbar', command=tr.yview)
        scroll.pack(side='right', fill='y')
        tr.configure(yscrollcommand=scroll.set)
        tr.pack(fill='both', expand=True)
        tr.bind('<<TreeviewSelect>>', self.select)
        tr.bind('<Double-1>', self.open)
        tr.bind('<Return>', self.open)
        tr.bind('<BackSpace>', lambda e: self.visit(self.folder.parent))

        # Status note + 10 MiB capacity meter bar.
        meta_row = tk.Frame(body, bg=t['bg'], padx=16, pady=8)
        meta_row.grid(row=3, column=0, sticky='ew')
        self.note = tk.Label(meta_row, bg=t['bg'], fg=t['dim'], font=mono(11), anchor='w')
        self.note.pack(side='left', fill='x', expand=True)
        self.meter = tk.Canvas(meta_row, width=108, height=6, bg=t['line'], highlightthickness=0, bd=0)
        self.meter.pack(side='right', padx=(10, 0), pady=4)
        self._meter_fill = self.meter.create_rectangle(0, 0, 0, 6, fill=t['ink'], outline='')

        # Bottom hairline + filename + action buttons.
        tk.Frame(body, bg=t['line'], height=1).grid(row=4, column=0, sticky='ew')
        bottom = tk.Frame(body, bg=t['bg'], padx=16, pady=12)
        bottom.grid(row=5, column=0, sticky='ew')
        self.name = entry(bottom, mono(12))
        self.name.pack(side='left', expand=True, fill='x', ipady=6)
        self.name.insert(0, initial)
        self.name.bind('<Return>', self.finish)
        btn(bottom, 'CANCEL', w.destroy).pack(side='left', padx=8)
        btn(bottom, 'SAVE' if initial else 'SEND', self.finish, True).pack(side='left')

        w.bind('<Escape>', lambda e: w.destroy())
        self.folder = Path.home()
        downloads = self.folder / 'Downloads'
        self.visit(downloads if initial and downloads.is_dir() else self.last or self.folder)
        w.grab_set()
        tr.focus_set()

    def _update_meter(self, size=0):
        if self.saving:
            self.meter.coords(self._meter_fill, 0, 0, 0, 6)
            return
        ratio = min(1.0, size / LIMIT) if LIMIT else 0.0
        px = int(round(108 * ratio)) if size > 0 else 0
        color = ACCENT if size > LIMIT else self.t['ink']
        self.meter.coords(self._meter_fill, 0, 0, px, 6)
        self.meter.itemconfigure(self._meter_fill, fill=color)

    def visit(self, path):
        try:
            path = path.resolve()
            files = sorted(
                (p for p in path.iterdir() if not p.name.startswith('.')),
                key=lambda p: (not p.is_dir(), p.name.casefold()),
            )
        except (OSError, RuntimeError):
            self.note.config(text='Cannot open this folder.', fg=ACCENT)
            return
        self.folder = path
        self.location.delete(0, 'end')
        self.location.insert(0, str(path))
        self.location.xview_moveto(1)
        self.tree.delete(*self.tree.get_children())
        self.items = {}
        for p in files:
            folder = p.is_dir()
            try:
                if not folder and not p.is_file():
                    continue
                size = p.stat().st_size
            except OSError:
                continue
            if folder:
                detail = 'Folder'
                tag = 'folder'
            else:
                detail = f'{size / 1048576:.1f} MiB' if size >= 1048576 else f'{size:,} B'
                tag = 'oversize' if (not self.saving and size > LIMIT) else 'file'
            key = self.tree.insert('', 'end', values=('  ' + p.name, detail), tags=(tag,))
            self.items[key] = p
        self.tree.yview_moveto(0)
        if not self.saving:
            self.name.delete(0, 'end')
        self._update_meter(0)
        self.note.config(
            text='Choose a new filename' if self.saving else 'Limit  ·  10 MiB max per file',
            fg=self.t['dim'],
        )

    def select(self, event):
        p = self.items.get(self.tree.focus())
        if p and p.is_file() and not self.saving:
            self.name.delete(0, 'end')
            self.name.insert(0, p.name)
            try:
                size = p.stat().st_size
            except OSError:
                return
            self._update_meter(size)
            if size > LIMIT:
                self.note.config(
                    text=f'Exceeds 10 MiB limit ({size / 1048576:.1f} MiB)  ·  0x05',
                    fg=ACCENT,
                )
            else:
                sz_lbl = f'{size / 1048576:.1f} MiB' if size >= 1048576 else f'{size:,} B'
                self.note.config(text=f'Selected  ·  {sz_lbl} of 10 MiB', fg=self.t['dim'])

    def open(self, event):
        p = self.items.get(self.tree.focus())
        if p and p.is_dir():
            self.visit(p)
        elif p and not self.saving:
            self.select(event)
            self.finish()

    def finish(self, event=None):
        name = self.name.get()
        if not name or Path(name).name != name or name in ('.', '..'):
            self.note.config(text='Enter a filename in the current folder.', fg=ACCENT)
            return
        path = self.folder / name
        if self.saving and path.exists():
            self.note.config(text='Already exists. Choose another filename.', fg=ACCENT)
            return
        if not self.saving:
            if not path.is_file() or path.stat().st_size > LIMIT:
                self.note.config(text='Select a file up to 10 MiB (0x05).', fg=ACCENT)
                return
            Picker.last = self.folder
        self.result = str(path)
        self.win.destroy()

    def show(self):
        self.win.wait_window()
        return self.result
