"""Dark desktop chat. All drawing and Tk events run on the main thread."""
import tkinter as tk
from tkinter import font, messagebox
from datetime import datetime
from collections import defaultdict, deque
from functools import lru_cache
from PIL import Image, ImageDraw, ImageTk
import identity
from invite import qr_image
import subprocess
from protocol import APP_NAME, net

SIDE, BG, FIELD = '#0c1323', '#070c19', '#151f35'
INK, DIM, ACCENT = '#eff5ff', '#99abc9', '#63daff'
LINE, SELECT = '#1e2c46', '#192d50'
PALETTE = [('#203b66','#8adcff'),('#39274d','#edb4ff'),('#24355e','#abbaff'),
           ('#2b2957','#c0b4ff'),('#143d50','#78e0ff')]
FAMILY = 'Noto Sans'


def face(size, bold=False):
    return (FAMILY, -size, 'bold' if bold else 'normal')


def label(c, x, y, value, size=14, color=INK, bold=False, anchor='w', **kw):
    return c.create_text(x,y,text=value,font=face(size,bold),fill=color,anchor=anchor,**kw)


def canvas(parent, color=SIDE, **kw):
    return tk.Canvas(parent,bg=color,highlightthickness=0,bd=0,**kw)


def clear(c):
    c.delete('all')
    c.images = []


def picture(c,x,y,image):
    c.images.append(image)
    c.create_image(x,y,image=image,anchor='nw')


@lru_cache(160)
def shape(root,w,h,r,color,icon=None,stroke=INK):
    # Render curves at triple resolution for smooth edges in Tk.
    im = Image.new('RGBA',(w*3,h*3))
    d = ImageDraw.Draw(im)
    if color:
        d.rounded_rectangle((0,0,w*3-1,h*3-1),r*3,fill=color)
    if icon:
        def box(*coords):
            return tuple(round((v+(w if i%2==0 else h)/2-12)*3) for i,v in enumerate(coords))
        def path(*coords):
            d.line(box(*coords),fill=stroke,width=5,joint='curve')
        def circle(*coords):
            d.ellipse(box(*coords),outline=stroke,width=5)
        if icon=='search':
            circle(3,3,17,17)
            path(15,15,21,21)
        elif icon=='group':
            circle(5,4,13,12)
            d.arc(box(2,14,16,26),180,360,fill=stroke,width=5)
            d.arc(box(10,4,18,12),285,75,fill=stroke,width=5)
            d.arc(box(8,14,21,26),280,360,fill=stroke,width=5)
        elif icon=='send':
            d.polygon(box(3,3,23,12,3,21,5,13,16,12,5,11),fill=stroke)
        elif icon=='clip':
            path(9,12,15,6,17,6,18,7,18,9,9,18,6,18,4,16,4,13,15,2)
            path(15,2,19,2,22,5,22,9,11,20,8,22,5,22,2,20,1,17)
        elif icon=='exit':
            path(11,4,4,4,4,20,11,20)
            path(10,12,21,12)
            path(16,7,21,12,16,17)
        elif icon=='file':
            path(5,2,14,2,20,8,20,22,5,22,5,2)
            path(14,2,14,8,20,8)
            path(9,13,16,13)
            path(9,17,14,17)
    return ImageTk.PhotoImage(im.resize((w,h),Image.Resampling.LANCZOS),master=root)


def tile(c,x,y,w,h,r,color,icon=None,stroke=INK):
    if h>150 and not icon:
        # Cache only the curved ends of tall messages.
        end=shape(c.winfo_toplevel(),w,2*r,r,color)
        picture(c,x,y,end)
        picture(c,x,y+h-2*r,end)
        c.create_rectangle(x,y+r,x+w,y+h-r,fill=color,outline='')
    else:
        picture(c,x,y,shape(c.winfo_toplevel(),w,h,r,color,icon,stroke))


def avatar(c,x,y,name,online=False):
    if name=='ALL':
        tile(c,x,y,42,42,21,'#182e52','group','#80dfff')
        return
    bg,fg = PALETTE[sum(map(ord,name))%len(PALETTE)]
    tile(c,x,y,42,42,21,bg)
    label(c,x+21,y+21,''.join(p[0] for p in name.split()[:2]).upper(),16,fg,True,'center')
    if online:
        tile(c,x+29,y+29,14,14,7,c['bg'])
        tile(c,x+31,y+31,10,10,5,ACCENT)


def button(c,x,y,w,h,fn):
    hit=c.create_rectangle(x,y,x+w,y+h,fill='',outline='')
    c.tag_bind(hit,'<Enter>',lambda e:c.config(cursor='hand2'))
    c.tag_bind(hit,'<Leave>',lambda e:c.config(cursor=''))
    c.tag_bind(hit,'<Button-1>',lambda e:fn())


def field(c,bg,placeholder,size=15):
    entry=tk.Entry(c,relief='flat',bg=bg,fg=INK,insertbackground=ACCENT,
                   selectbackground='#2457ae',font=face(size),highlightthickness=0)
    hint=tk.Label(c,text=placeholder,font=face(size),fg=DIM,bg=bg,bd=0,cursor='xterm')
    value=tk.StringVar(master=c)
    entry.configure(textvariable=value)
    entry.value=value
    def update(*args):
        if value.get():
            hint.place_forget()
        else:
            hint.place(in_=entry,x=3,rely=.5,anchor='w')
    hint.bind('<Button-1>',lambda e:entry.focus_set())
    value.trace_add('write',update)
    update()
    return entry


class LoginWindow:
    def __init__(self,gui,unused=None):
        self.root=tk.Tk()
        self.root.title(APP_NAME)
        identity.install(self.root)
        self.root.resizable(False,False)
        self.login=None
        c=canvas(self.root,width=392,height=352)
        c.pack()
        clear(c)
        picture(c,0,0,ImageTk.PhotoImage(identity.sky(392,352),master=self.root))
        picture(c,35,44,self.root.mark)
        picture(c,95,51,self.root.lettering)
        label(c,36,132,'Choose a display name',16,INK,True)
        tile(c,36,157,320,48,11,FIELD)
        self.entry=field(c,FIELD,'Your name')
        self.entry.place(x=49,y=166,width=290,height=30)
        tile(c,36,232,320,46,11,ACCENT)
        label(c,196,255,'Join chat',15,BG,True,'center')
        button(c,36,232,320,46,self.get_login_event)
        self.entry.bind('<Return>',self.get_login_event)
        self.root.protocol('WM_DELETE_WINDOW',self.root.quit)
        self.entry.focus_set()
        self.run()

    def get_login_event(self,event=None):
        name=self.entry.get().strip()
        if name and name!='ALL' and ';' not in name and len(name.encode())<=64:
            self.login=name
            self.root.quit()
        else:
            messagebox.showwarning(APP_NAME,'Choose a short name without semicolons. ALL is reserved.')

    def run(self):
        self.root.mainloop()
        shape.cache_clear()
        self.root.destroy()


class ChatWindow:
    def __init__(self,gui,unused=None):
        self.gui=gui
        self.login=gui.login_window.login
        self.root=r=tk.Tk()
        r.title(f'{APP_NAME}  ·  {self.login}')
        identity.install(r)
        r.geometry('1030x690')
        r.minsize(760,500)
        r.config(bg=LINE)
        r.protocol('WM_DELETE_WINDOW',self.close)
        r.columnconfigure(1,weight=1)
        r.rowconfigure(1,weight=1)
        self.invite_window=None
        self.target='ALL' 
        self.people=[]
        self.connected=True
        self.history=defaultdict(lambda:deque(maxlen=250))
        self.unread=defaultdict(int)
        self.drafts={}
        self.side=side=tk.Frame(r,bg=SIDE,width=284)
        side.grid(row=0,column=0,rowspan=3,sticky='ns',padx=(0,1))
        top=canvas(side,width=284,height=132)
        top.pack()
        clear(top)
        picture(top,17,22,r.mark)
        picture(top,76,29,r.lettering)
        tile(top,16,76,252,39,10,FIELD)
        tile(top,27,84,22,22,0,None,'search',DIM)
        self.search=field(top,FIELD,'Search chats',14)
        self.search.place(x=56,y=81,width=201,height=29)
        self.search.value.trace_add('write',lambda *a:self.rows())
        if gui.hosting:
            self.stop_button=tk.Button(side,text='Stop server',command=self.close,
                bg='#302035',fg='#ffb4c0',activebackground='#49243a',activeforeground=INK,
                font=face(14,True),relief='flat',highlightthickness=0,cursor='hand2',pady=8)
            self.stop_button.pack(side='bottom',fill='x',padx=18,pady=(0,16))
        self.profile=canvas(side,width=284,height=77)
        self.profile.pack(side='bottom')
        self.list=canvas(side,width=284,height=1)
        self.list.pack(fill='y',expand=True)
        self.header=canvas(r,height=76,width=1)
        self.header.grid(row=0,column=1,sticky='ew',pady=(0,1))
        self.chat=canvas(r,BG,width=1,height=1)
        self.chat.grid(row=1,column=1,sticky='nsew')
        self.bar=canvas(r,BG,height=82,width=1)
        self.bar.grid(row=2,column=1,sticky='ew')
        self.entry=field(self.bar,FIELD,'Type a message')
        self.entry.bind('<Return>',self.send_entry_event)
        self.entry.focus_set()
        self.chat.bind('<Configure>',lambda e:self.draw())
        self.bar.bind('<Configure>',lambda e:self.composer())
        self.header.bind('<Configure>',lambda e:self.heading())
        for c in (self.list,self.chat):
            c.configure(yscrollincrement=4)
            for key in ('<Button-4>','<Button-5>','<MouseWheel>'):
                c.bind(key,self.scroll)
        r.bind('<Control-f>',lambda e:self.search.focus_set())
        r.bind('<Control-o>',lambda e:self.attach())
        self.rows()
        if self.gui.hosting:
            r.after(250,self.show_invite)

    def show_invite(self):
        if not self.connected or not self.gui.hosting:
            return
        if self.invite_window and self.invite_window.winfo_exists():
            self.invite_window.lift()
            return
        try:
            image=qr_image(self.gui.host)
        except (OSError,ValueError,subprocess.SubprocessError):
            messagebox.showinfo(APP_NAME,'QR unavailable. Enter '+self.gui.host+' in Hermes on your phone.')
            return
        self.invite_window=w=tk.Toplevel(self.root)
        w.title('Hermes · Connect phone')
        w.transient(self.root)
        w.resizable(False,False)
        w.configure(bg=SIDE,padx=28,pady=24)
        tk.Label(w,text='Connect your phone',bg=SIDE,fg=INK,font=face(21,True)).pack()
        tk.Label(w,text='On the same hotspot, open Hermes, enter\nyour name and tap Scan laptop QR.',
                 bg=SIDE,fg=DIM,font=face(14),justify='center').pack(pady=(8,18))
        w.code=ImageTk.PhotoImage(image,master=w)
        tk.Label(w,image=w.code,bd=0,bg='white').pack()
        tk.Label(w,text=self.gui.host,bg=SIDE,fg=ACCENT,font=face(16,True)).pack(pady=(12,6))
        tk.Label(w,text='Or open in a browser on this Wi-Fi',bg=SIDE,fg=DIM,font=face(13)).pack()
        tk.Label(w,text=f'http://{self.gui.host}:8890/',bg=SIDE,fg=INK,font=face(14,True)).pack(pady=(3,14))
        tk.Button(w,text='Done',command=w.destroy,relief='flat',highlightthickness=0,
                  cursor='hand2',bg=FIELD,fg=INK,font=face(14,True),pady=8).pack(fill='x')
        w.bind('<Escape>',lambda e:w.destroy())
        w.update_idletasks()
        x=self.root.winfo_rootx()+(self.root.winfo_width()-w.winfo_width())//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-w.winfo_height())//2
        w.geometry(f'+{max(0,x)}+{max(0,y)}')

    def run(self):
        self.root.mainloop()
        shape.cache_clear()
        self.root.destroy()

    def scroll(self,event):
        c=event.widget
        c.yview_scroll(-12 if event.num==4 or event.delta>0 else 12,'units')
        if c is self.chat:
            c.coords('sky',0,c.canvasy(0))

    def close(self):
        self.gui.notify_server()
        self.root.quit()

    def active(self):
        return self.connected and (self.target=='ALL' or self.target in self.people)

    def rows(self):
        c=self.profile
        clear(c)
        c.create_line(0,0,284,0,fill=LINE)
        avatar(c,18,17,self.login,self.connected)
        label(c,73,28,short(self.login,17),15,INK,True)
        label(c,73,49,self.gui.host if self.connected else 'Disconnected',12,DIM)
        tile(c,238,26,24,24,0,None,'exit',DIM)
        button(c,230,17,44,44,self.close)
        c=self.list
        clear(c)
        query=self.search.get().strip().casefold()
        def row(name,y):
            title='Group chat' if name=='ALL' else name
            if query not in title.casefold():
                return y
            if self.target==name:
                tile(c,10,y,264,68,10,SELECT)
                tile(c,10,y+17,3,34,1,ACCENT)
            avatar(c,21,y+13,name,name in self.people)
            label(c,76,y+22,short(title,17),15,INK,True)
            preview='Online' if name in self.people else 'Offline'
            if name=='ALL':
                preview='Everyone in this room'
            if self.history[name]:
                who,text,stamp,file=self.history[name][-1]
                preview=('You' if who==self.login else who)+' · '+text
            label(c,76,y+45,short(preview,21),13,DIM)
            if self.unread[name]:
                tile(c,238,y+22,24,24,12,ACCENT)
                label(c,250,y+34,str(min(self.unread[name],99)),12,BG,True,'center')
            button(c,10,y,264,68,lambda:self.select(name))
            return y+70
        y=row('ALL',0)
        offline=[n for n in self.history if n!='ALL' and n not in self.people and self.history[n]]
        for title,names in [('Others online',self.people),('Offline',offline)]:
            if title=='Offline' and not names:
                continue
            label(c,22,y+27,f'{title.upper()}   /   {len(names):02}',11,DIM,True)
            y+=49
            for name in names:
                y=row(name,y)
        c.configure(scrollregion=(0,0,284,y))

    def heading(self):
        c=self.header
        clear(c)
        avatar(c,24,17,self.target)
        group=self.target=='ALL'
        title='Group chat' if group else self.target
        if self.gui.hosting and self.connected:
            x=c.winfo_width()-128
            tile(c,x,20,108,36,10,SELECT)
            label(c,x+54,38,'Show QR',14,ACCENT,True,'center')
            button(c,x,20,108,36,self.show_invite)
        label(c,79,27,short(title,19 if self.gui.hosting else 30),17,INK,True)
        status=f'{len(self.people)+1} online' if group else 'Online'
        if not self.active():
            status='Offline' if self.connected else 'Disconnected'
        label(c,79,50,status,13,ACCENT if self.active() else DIM)

    def composer(self):
        c=self.bar
        clear(c)
        w=c.winfo_width()
        if w<120:
            return
        tile(c,20,10,w-100,50,16,FIELD)
        tile(c,36,23,24,24,0,None,'clip',DIM)
        button(c,24,10,46,50,self.attach)
        tile(c,w-70,10,50,50,16,ACCENT if self.active() else FIELD,'send',BG if self.active() else DIM)
        button(c,w-70,10,50,50,self.send_entry_event)
        self.entry.place(x=71,y=19,width=w-172,height=32)
        self.entry.configure(state='normal' if self.active() else 'disabled')

    def attach(self):
        if self.active() and self.people:
            self.gui.attach()
        elif self.connected:
            messagebox.showinfo(APP_NAME,'Select a chat with someone online.')

    def select(self,name):
        self.drafts[self.target]=self.entry.get()
        self.target=name
        self.entry.value.set(self.drafts.get(name,''))
        self.unread[name]=0
        self.rows()
        self.heading()
        self.draw()
        self.composer()
        self.entry.focus_set()

    def update_login_list(self,names):
        self.people=sorted(n for n in names if n not in ('ALL',self.login))
        self.rows()
        self.heading()
        self.composer()

    def disconnect(self):
        if self.invite_window and self.invite_window.winfo_exists():
            self.invite_window.destroy()
        self.connected=False
        self.update_login_list([])

    def send_entry_event(self,event=None):
        text=self.entry.get().strip()
        if not self.active() or not text:
            return
        if not self.people:
            messagebox.showinfo(APP_NAME,'Wait for someone else to join first.')
            return
        if len(text)>4096:
            messagebox.showinfo(APP_NAME,'Messages can contain up to 4,096 characters.')
            return
        if self.gui.send(net.MSG_TYPE_TEXT,self.target,text.encode()):
            self.entry.delete(0,'end')
            self.add(self.login,self.target,text)

    def add(self,sender,target,text,file=False):
        room=target if sender==self.login or target=='ALL' else sender
        self.history[room].append((sender,text[:4096],datetime.now().strftime('%H:%M'),file))
        if room!=self.target:
            self.unread[room]+=1
        else:
            self.draw()
        self.rows()

    def draw(self):
        c=self.chat
        clear(c)
        w,h=c.winfo_width(),c.winfo_height()
        if w<200:
            return
        if getattr(self,'sky_size',None)!=(w,h):
            self.sky_size=(w,h)
            self.sky=ImageTk.PhotoImage(identity.sky(w,h),master=self.root)
        c.create_image(0,0,image=self.sky,anchor='nw',tags='sky')
        messages=self.history[self.target]
        if not messages:
            picture(c,w//2-24,h//2-41,self.root.mark)
            label(c,w//2,h//2+19,'Start the conversation',16,INK,True,'center')
            c.config(scrollregion=(0,0,w,h))
            return
        tile(c,w//2-35,19,70,27,13,FIELD)
        label(c,w//2,32,'Today',12,DIM,True,'center')
        y=66
        for sender,text,stamp,file in messages:
            mine=sender==self.login
            show_name=not mine and self.target=='ALL'
            pad=34 if file else 0
            item=label(c,0,0,text,15,INK,False,'nw',width=int(w*.63)-pad)
            a,b,right,bottom=c.bbox(item)
            bw=max(right-a+pad+28,91)
            if show_name:
                bw=max(bw,min(w*.65,font.Font(font=face(13,True)).measure(short(sender,22))+30))
            bh=bottom-b+38+20*show_name
            x=w-bw-30 if mine else 30
            tile(c,int(x),y,int(bw),bh,12,'#214bb2' if mine else FIELD)
            if show_name:
                label(c,x+14,y+19,short(sender,22),13,PALETTE[sum(map(ord,sender))%5][1],True)
            ty=y+10+20*show_name
            if file:
                tile(c,x+13,ty,24,24,0,None,'file',INK)
            c.coords(item,x+14+pad,ty)
            c.tag_raise(item)
            label(c,x+bw-12,y+bh-13,stamp,11,'#c3ddff' if mine else DIM,False,'e')
            y+=bh+10
        offset=max(0,h-y-6)
        if offset:
            c.move('all',0,offset)
        c.config(scrollregion=(0,0,w,max(h,y+6)))
        c.yview_moveto(1)
        c.coords('sky',0,c.canvasy(0))


def short(text,n):
    return text if len(text)<=n else text[:n-1]+'…'
