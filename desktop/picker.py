"""Dark, keyboard accessible local file browser for Hermes."""
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from gui import SIDE, FIELD, BG, DIM, ACCENT, INK, SELECT, LINE, face
from protocol import LIMIT

class Picker:
    last = None

    def __init__(self, parent, title, initial=''):
        self.result = None
        self.saving = bool(initial)
        self.win = w = tk.Toplevel(parent)
        w.title('Hermes')
        w.transient(parent)
        w.configure(bg=SIDE,padx=22,pady=18)
        w.geometry('620x486')
        w.minsize(470,390)
        w.columnconfigure(0,weight=1)
        w.rowconfigure(2,weight=1)
        tk.Label(w,text=title,fg=INK,bg=SIDE,font=face(17,True),anchor='w',wraplength=520).grid(row=0,sticky='ew')
        nav=tk.Frame(w,bg=SIDE)
        nav.grid(row=1,sticky='ew',pady=12)
        def btn(box,text,cmd,primary=False):
            return tk.Button(box,text=text,command=cmd,relief='flat',bd=0,
                highlightthickness=0,font=face(13,True),cursor='hand2',padx=13,pady=7,
                bg=ACCENT if primary else FIELD,fg=BG if primary else INK,
                activebackground=SELECT,activeforeground=INK)
        btn(nav,'Up',lambda:self.visit(self.folder.parent)).pack(side='left')
        btn(nav,'Home',lambda:self.visit(Path.home())).pack(side='left',padx=6)
        def entry(box):
            return tk.Entry(box,relief='flat',highlightthickness=1,highlightbackground=LINE,
                highlightcolor=ACCENT,bg=BG,fg=INK,insertbackground=ACCENT,
                selectbackground=SELECT,font=face(14))
        self.location=entry(nav)
        self.location.pack(side='left',expand=True,fill='x',ipady=6)
        self.location.bind('<Return>',lambda e:self.visit(Path(self.location.get()).expanduser()))
        style=ttk.Style(w)
        style.theme_use('clam')
        style.configure('Treeview',background=BG,fieldbackground=BG,foreground=INK,
                        borderwidth=0,rowheight=31,font=face(14),lightcolor=BG,darkcolor=BG)
        style.map('Treeview',background=[('selected',SELECT)],foreground=[('selected',ACCENT)])
        style.configure('Treeview.Heading',background=FIELD,foreground=DIM,font=face(12,True),
                        relief='flat',borderwidth=0,padding=5)
        style.map('Treeview.Heading',background=[('active',FIELD)])
        style.configure('Vertical.TScrollbar',background=SELECT,troughcolor=BG,arrowcolor=DIM,
                        bordercolor=BG,lightcolor=SELECT,darkcolor=SELECT)
        style.map('Vertical.TScrollbar',background=[('active',LINE)])
        box=tk.Frame(w,bg=BG)
        box.grid(row=2,sticky='nsew')
        t=self.tree=ttk.Treeview(box,columns=('name','size'),show='headings',selectmode='browse',height=5)
        t.heading('name',text='Name',anchor='w')
        t.heading('size',text='Size',anchor='e')
        t.column('size',width=105,anchor='e',stretch=False)
        t.tag_configure('folder',foreground=ACCENT)
        scroll=ttk.Scrollbar(box,command=t.yview)
        scroll.pack(side='right',fill='y')
        t.configure(yscrollcommand=scroll.set)
        t.pack(fill='both',expand=True)
        t.bind('<<TreeviewSelect>>',self.select)
        t.bind('<Double-1>',self.open)
        t.bind('<Return>',self.open)
        t.bind('<BackSpace>',lambda e:self.visit(self.folder.parent))
        self.note=tk.Label(w,bg=SIDE,fg=DIM,font=face(12),anchor='w')
        self.note.grid(row=3,sticky='ew',pady=7)
        bottom=tk.Frame(w,bg=SIDE)
        bottom.grid(row=4,sticky='ew')
        self.name=entry(bottom)
        self.name.pack(side='left',expand=True,fill='x',ipady=7)
        self.name.insert(0,initial)
        self.name.bind('<Return>',self.finish)
        btn(bottom,'Cancel',w.destroy).pack(side='left',padx=9)
        btn(bottom,'Save' if initial else 'Send',self.finish,True).pack(side='left')
        w.bind('<Escape>',lambda e:w.destroy())
        self.folder=Path.home()
        downloads=self.folder/'Downloads'
        self.visit(downloads if initial and downloads.is_dir() else self.last or self.folder)
        w.grab_set()
        t.focus_set()

    def visit(self,path):
        try:
            path=path.resolve()
            files=sorted((p for p in path.iterdir() if not p.name.startswith('.')),
                         key=lambda p:(not p.is_dir(),p.name.casefold()))
        except (OSError,RuntimeError):
            self.note.config(text='Cannot open this folder.')
            return
        self.folder=path
        self.location.delete(0,'end')
        self.location.insert(0,str(path))
        self.location.xview_moveto(1)
        self.tree.delete(*self.tree.get_children())
        self.items={}
        for p in files:
            folder=p.is_dir()
            try:
                if not folder and not p.is_file(): continue
                size=p.stat().st_size
            except OSError: continue
            detail='Folder' if folder else (f'{size/1048576:.1f} MiB' if size>=1048576 else f'{size:,} B')
            key=self.tree.insert('','end',values=('  '+p.name,detail),tags=('folder' if folder else 'file',))
            self.items[key]=p
        self.tree.yview_moveto(0)
        if not self.saving: self.name.delete(0,'end')
        self.note.config(text='Choose a new filename' if self.saving else 'Maximum file size  ·  10 MiB')

    def select(self,event):
        p=self.items.get(self.tree.focus())
        if p and p.is_file() and not self.saving:
            self.name.delete(0,'end')
            self.name.insert(0,p.name)

    def open(self,event):
        p=self.items.get(self.tree.focus())
        if p and p.is_dir(): self.visit(p)
        elif p and not self.saving:
            self.select(event)
            self.finish()

    def finish(self,event=None):
        name=self.name.get()
        if not name or Path(name).name!=name or name in ('.','..'):
            self.note.config(text='Enter a filename in the current folder.')
            return
        path=self.folder/name
        if self.saving and path.exists():
            self.note.config(text='Already exists. Choose another filename.')
            return
        if not self.saving:
            if not path.is_file() or path.stat().st_size>LIMIT:
                self.note.config(text='Select a file up to 10 MiB.')
                return
            Picker.last=self.folder
        self.result=str(path)
        self.win.destroy()

    def show(self):
        self.win.wait_window()
        return self.result
