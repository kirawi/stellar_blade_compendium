"""Cuts the 67 models of the Data Bank out of a 4K recording (YouTube bq9WzxM8cQk, format 315).
Usage: enemy_pictures.py VIDEO [slug ...]   (needs ffmpeg, scipy, pillow). Writes assets/img/enemies/SLUG.webp and SLUG-s.webp"""
import subprocess, sys, os, numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from scipy import ndimage as nd
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets/img/enemies'); os.makedirs(OUT, exist_ok=True)
T = dict(thornhead=189.5, creeper=189.7, mite=197.4, **{'mutated-mite': 202.6, 'boarlet': 207.7, 'tentacle': 212.4, 'test-subject': 228.0, 'skulling': 228.5, 'lesser-lurker': 237.2, 'broken-droid': 245.2, 'aid-drone': 260.0, 'kokeshi': 268.1,
 'beholder': 270.3, 'mutated-creeper': 277.8, 'barnacle': 283.2, 'cricket-boomer': 289.6, 'cricket-slasher': 296.2, 'cricket-butcher': 306.6, 'guardian': 307.0, 'heavy-guardian': 312.2, 'cannon-guardian': 317.3, 'hydra': 321.3, 'defiler': 326.4, 'infector': 332.8,
 'old-droid': 341.8, 'guard-turret': 342.2, 'turret-droid': 348.0, 'waster': 357.9, 'hedgeboar': 358.6, 'mutated-boarlet': 369.1, 'dozer': 376.0, 'mutated-hydra': 377.1, 'mutated-defiler': 391.0, 'hive': 392.0, 'machine-hive': 398.8, 'skull-trooper': 405.4,
 'skull-fighter': 414.2, 'skull-gunner': 418.3, 'skull-berserker': 426.2, 'lurker': 431.8, 'lesser-behemoth': 438.6, 'cocoon': 445.2, 'lump': 452.7, 'battle-droid': 461.6, 'heavy-droid': 467.6, 'droid': 473.4, 'sentryborg': 478.5, 'houndborg': 484.0,
 'brute': 489.5, 'abaddon': 503.6, 'corrupter': 504.3, 'maelstrom': 518.6, 'stalker': 519.4, 'juggernaut': 528.8, 'behemoth': 544.2, 'belial': 548.2, 'karakuri': 558.1, 'democrawler': 567.1, 'tachy': 589.6, 'gigas': 580.0, 'demogorgon': 599.2,
 'unidentified-naytiba': 608.1, 'orcal': 619.2, 'raven': 648.3, 'elder-naytiba': 679.8, 'adam': 649.0, 'providence': 682.2})
def fill(z, m):
    """Fills the masked strokes from what lies around them, small steps first."""
    z = z.astype(float); left = m.astype(bool)
    for s in (2, 4, 8, 16):
        k = nd.gaussian_filter((~left).astype(float), s); ok = left & (k > .12)
        for c in range(3): z[..., c][ok] = (nd.gaussian_filter(np.where(left, 0, z[..., c]), s) / np.maximum(k, 1e-6))[ok]
        left &= ~ok
    return z.round().clip(0, 255).astype(np.uint8)
def cut(s):
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', str(T[s]), '-i', sys.argv[1], '-frames:v', '1', '-threads', '3', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], capture_output=True).stdout
    im = np.frombuffer(raw, np.uint8).reshape(2160, 3840, 3).copy()
    # the title (orange, top left of the model) and the thin line under it: find the strokes, fill them from their surroundings
    y0, y1, x0, x1 = 380, 470, 1880, 2920; z = im[y0:y1, x0:x1]; g = z.max(2).astype(np.int16); base = nd.median_filter(z.max(2)[::2, ::2], 21).repeat(2, 0).repeat(2, 1).astype(np.int16)
    m = np.zeros(g.shape, np.uint8); tw = min(g.shape[1], 60 + 23 * len(s)); m[:62, :tw] = (g[:62, :tw] - base[:62, :tw] > 14); col = z[:, :, 2].astype(np.int16) - z[:, :, 0]
    m[:62, :tw] &= (col[:62, :tw] > 8).astype(np.uint8); rows = (g - base > 3).mean(1); ln = [r for r in range(50, 90) if rows[r] > .45]
    for r in ln: m[r] = 1
    m = nd.binary_dilation(m, iterations=4); im[y0:y1, x0:x1] = fill(z, m)
    a = Image.fromarray(im[270:1996, 1816:3830, ::-1]); a.save(f'{OUT}/{s}.webp', quality=84, method=5)
    b = np.asarray(a.convert('L').resize((201, 172)), float); w = np.clip(b - np.percentile(b, 72), 0, None); c = (w.sum(0) * np.arange(201)).sum() / w.sum() * 10
    l = int(min(max(0, c - a.height / 2), a.width - a.height)); a.crop((l, 0, l + a.height, a.height)).resize((560, 560), Image.LANCZOS).save(f'{OUT}/{s}-s.webp', quality=80, method=5)
if __name__ == '__main__':
    with ThreadPoolExecutor(7) as e: list(e.map(cut, sys.argv[2:] or T))
