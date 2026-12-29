"""Hermes vector lettering, winged H and quiet orbital backdrop."""
from random import Random
from PIL import Image, ImageDraw, ImageTk
from math import exp

LOGO_INK = '#f5f5f5'

def emblem(width):
    """Single silhouette with a pair of swept wings built into the H."""
    im = Image.new('RGBA', (480, 320))
    outline = [(6, 9), (46, 16), (49, 34), (71, 34), (74, 16),
               (114, 9), (104, 22), (86, 25), (77, 69), (65, 74),
               (69, 46), (51, 46), (55, 74), (43, 69), (34, 25), (16, 22)]
    ImageDraw.Draw(im).polygon([(x*4, y*4) for x, y in outline], fill=LOGO_INK)
    return im.resize((width, round(width*2/3)), Image.Resampling.LANCZOS)

def wordmark():
    # Custom squared capitals with open corners.
    im=Image.new('RGBA',(132*4,20*4))
    d=ImageDraw.Draw(im)
    letters=[
        [[(1,1),(1,19)],[(15,1),(15,19)],[(1,10),(15,10)]],
        [[(15,2),(1,2),(1,18),(15,18)],[(1,10),(13,10)]],
        [[(1,19),(1,2),(13,2),(15,4),(15,9),(13,11),(1,11)],[(8,11),(16,19)]],
        [[(1,19),(1,2),(3,2),(9,11),(15,2),(17,2),(17,19)]],
        [[(15,2),(1,2),(1,18),(15,18)],[(1,10),(13,10)]],
        [[(15,2),(3,2),(1,4),(1,8),(3,10),(13,10),(15,12),(15,16),(13,18),(1,18)]]]
    for left,paths in zip([1,23,45,68,92,114],letters):
        for path in paths:
            d.line([((left+x)*4,y*4) for x,y in path],fill=LOGO_INK,width=11,joint='curve')
    return im.resize((119,18),Image.Resampling.LANCZOS)

def install(root):
    root.mark=ImageTk.PhotoImage(emblem(48),master=root)
    root.lettering=ImageTk.PhotoImage(wordmark(),master=root)
    icon=Image.new('RGBA',(128,128))
    ImageDraw.Draw(icon).rounded_rectangle((0,0,127,127),radius=32,fill='#141414')
    icon.alpha_composite(emblem(110),(9,28))
    root.icon=ImageTk.PhotoImage(icon,master=root)
    root.iconphoto(True,root.icon)

def sky(width,height):
    # Faint blue planetary limb with a cyan sunrise on the far right.
    w,h=300,180
    im=Image.new('RGB',(w,h))
    pixels=im.load()
    for j in range(h):
        for i in range(w):
            x,y=i/w,j/h
            edge=y-(.14+1.3*(1-x)**2)
            light=exp(-((x-.85)/.3)**2)
            glow=light*(exp(-abs(edge)*9)*.47+exp(-abs(edge)*95)*.36)
            haze=exp(-((x-.75)**2+(y-.07)**2)*5)
            fade=min(1,(1-y)*4)
            pixels[i,j]=(7+int((7*haze+7*glow)*fade),12+int((13*haze+44*glow)*fade),25+int((35*haze+85*glow)*fade))
    im=im.resize((width,height),Image.Resampling.BICUBIC)
    d=ImageDraw.Draw(im)
    rng=Random(42)
    for _ in range(width*height//1650):
        x,y=rng.randrange(width),rng.randrange(height)
        if y>height*.93: continue
        a=rng.randrange(33,90)
        d.point((x,y),fill=(a,a+12,a+40))
        if a>87:
            d.point((x+1,y),fill=(50,75,110))
            d.point((x,y+1),fill=(50,75,110))
    return im
