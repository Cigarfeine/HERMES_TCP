"""Hermes vector lettering, winged H, monochrome dot-grid backdrop, and dithered bezel."""
import math
from random import Random
from PIL import Image, ImageDraw, ImageTk

LOGO_INK = '#f1eee7'


def emblem(width, color=LOGO_INK):
    """Single silhouette with a pair of swept wings built into the H."""
    im = Image.new('RGBA', (480, 320))
    outline = [(6, 9), (46, 16), (49, 34), (71, 34), (74, 16),
               (114, 9), (104, 22), (86, 25), (77, 69), (65, 74),
               (69, 46), (51, 46), (55, 74), (43, 69), (34, 25), (16, 22)]
    ImageDraw.Draw(im).polygon([(x * 4, y * 4) for x, y in outline], fill=color)
    return im.resize((width, round(width * 2 / 3)), Image.Resampling.LANCZOS)


def wordmark(color=LOGO_INK):
    """Custom squared capitals with open corners."""
    im = Image.new('RGBA', (132 * 4, 20 * 4))
    d = ImageDraw.Draw(im)
    letters = [
        [[(1, 1), (1, 19)], [(15, 1), (15, 19)], [(1, 10), (15, 10)]],
        [[(15, 2), (1, 2), (1, 18), (15, 18)], [(1, 10), (13, 10)]],
        [[(1, 19), (1, 2), (13, 2), (15, 4), (15, 9), (13, 11), (1, 11)], [(8, 11), (16, 19)]],
        [[(1, 19), (1, 2), (3, 2), (9, 11), (15, 2), (17, 2), (17, 19)]],
        [[(15, 2), (1, 2), (1, 18), (15, 18)], [(1, 10), (13, 10)]],
        [[(15, 2), (3, 2), (1, 4), (1, 8), (3, 10), (13, 10), (15, 12), (15, 16), (13, 18), (1, 18)]],
    ]
    for left, paths in zip([1, 23, 45, 68, 92, 114], letters):
        for path in paths:
            d.line([((left + x) * 4, y * 4) for x, y in path], fill=color, width=11, joint='curve')
    return im.resize((119, 18), Image.Resampling.LANCZOS)


def install(root):
    root.mark = ImageTk.PhotoImage(emblem(36), master=root)
    root.mark_dark = ImageTk.PhotoImage(emblem(44, '#232323'), master=root)
    root.mark_light = ImageTk.PhotoImage(emblem(44, '#f1eee7'), master=root)
    root.lettering = ImageTk.PhotoImage(wordmark(), master=root)
    icon = Image.new('RGBA', (128, 128))
    d = ImageDraw.Draw(icon)
    d.rounded_rectangle((0, 0, 127, 127), radius=24, fill='#232323')
    d.rounded_rectangle((4, 4, 123, 123), radius=20, outline='#3d3d3d', width=2)
    icon.alpha_composite(emblem(96), (16, 32))
    d.ellipse((100, 18, 112, 30), fill='#ff9100')
    root.icon = ImageTk.PhotoImage(icon, master=root)
    root.iconphoto(True, root.icon)


def sky(width, height, bg='#f1eee7', dot='#d5d0c5', step=20):
    """Subtle monochrome dot-grid backdrop matching the editorial theme."""
    width = max(1, int(width))
    height = max(1, int(height))
    im = Image.new('RGB', (width, height), bg)
    d = ImageDraw.Draw(im)
    for y in range(step // 2, height, step):
        for x in range(step // 2, width, step):
            d.point((x, y), fill=dot)
    return im


def dither_bezel(width, height, bg='#000000', dot='#2f2f2f', cell=2):
    """4x4 repeating checkerboard dithered bezel pattern."""
    width = max(1, int(width))
    height = max(1, int(height))
    tile_size = cell * 2
    tile = Image.new('RGB', (tile_size, tile_size), bg)
    d = ImageDraw.Draw(tile)
    d.rectangle((0, 0, cell - 1, cell - 1), fill=dot)
    d.rectangle((cell, cell, tile_size - 1, tile_size - 1), fill=dot)
    im = Image.new('RGB', (width, height), bg)
    for y in range(0, height, tile_size):
        for x in range(0, width, tile_size):
            im.paste(tile, (x, y))
    return im


def spiral_backdrop(width, height, bg='#232323', dot='#383838', accent='#ff9100'):
    """Quiet concentric dotted rings for the charcoal login header band."""
    width = max(1, int(width))
    height = max(1, int(height))
    im = Image.new('RGB', (width, height), bg)
    d = ImageDraw.Draw(im)
    cx = int(width * 0.88)
    cy = int(height * 0.50)
    rng = Random(8890)
    for ring in range(1, 9):
        r = ring * 18
        count = max(12, ring * 10)
        for i in range(count):
            ang = (2 * math.pi * i) / count + ring * 0.21
            px = int(cx + math.cos(ang) * r)
            py = int(cy + math.sin(ang) * r)
            if 0 <= px < width and 0 <= py < height:
                tone = accent if (ring == 3 and i % 15 == 0) else dot
                d.rectangle((px, py, px + 1, py + 1), fill=tone)
                if rng.random() > 0.72 and ring >= 4:
                    d.point((px + 2, py), fill=dot)
    return im
