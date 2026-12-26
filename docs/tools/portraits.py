"""Transparent cut-outs (DIR/SLUG-cut.png) -> assets/img/people/SLUG.webp and SLUG-face.webp. Usage: portraits.py DIR (needs Pillow)"""
import sys, glob, os
from PIL import Image
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for f in sorted(glob.glob(sys.argv[1] + '/*-cut.png')):
    n = os.path.basename(f)[:-8]; im = Image.open(f); im = im.crop((0, 0, im.width, 1960)); b = im.getchannel('A').point(lambda v: 255 * (v > 40)).getbbox(); im = im.crop(b)   # below 1960 stand the menu's button hints
    h = 925; w = round(im.width * h / im.height); im = im.resize((w, h), Image.LANCZOS); full = Image.new('RGBA', (w + 150, 1000)); full.paste(im, (75, 75)); full.save(f'{S}/assets/img/people/{n}.webp', quality=84, method=6)
    c = full.getchannel('A').crop((0, 75, w + 150, 330)).getbbox(); x = (c[0] + c[2]) // 2; face = full.crop((x - 150, 60, x + 150, 360)).resize((96, 96), Image.LANCZOS); face.save(f'{S}/assets/img/people/{n}-face.webp', quality=82); print(n, full.size)
