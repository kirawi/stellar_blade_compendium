"""Icons and suit pictures from _work/databank/raw -> assets/img/items, assets/img/suits. Usage: python item_pictures.py (needs Pillow)"""
import os, glob
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.dirname(S) + '/_work/databank/raw/'
def icon(f):
    o = f'{S}/assets/img/items/{os.path.basename(f)}'
    if not os.path.exists(o): im = Image.open(f).convert('RGBA'); im.thumbnail((256, 256)); im.save(o, quality=82, method=5)
def suit(f):
    b = os.path.splitext(os.path.basename(f))[0]
    if os.path.exists(f'{S}/assets/img/suits/{b}-s.webp'): return
    im = Image.open(f).convert('RGB'); a = im.copy(); a.thumbnail((1920, 1200)); a.save(f'{S}/assets/img/suits/{b}.webp', quality=80, method=5)
    im.thumbnail((560, 400)); im.save(f'{S}/assets/img/suits/{b}-s.webp', quality=78, method=5)
for d in ('items', 'suits'): os.makedirs(f'{S}/assets/img/{d}', exist_ok=True)
with ThreadPoolExecutor(8) as X: list(X.map(icon, glob.glob(R + 'icons/*.webp'))); list(X.map(suit, glob.glob(R + 'suits/*')))
print(len(os.listdir(S + '/assets/img/items')), 'icons,', len(os.listdir(S + '/assets/img/suits')) // 2, 'suits')
