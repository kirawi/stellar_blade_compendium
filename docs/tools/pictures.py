"""Pictures of scenes, enemies, places and people.
  pictures.py list                 joins content/pics/*.tsv (second, targets, caption) into content/pictures.tsv and checks them
  pictures.py local VIDEO          cuts every missing picture out of the local 480p copy
  pictures.py fetch [MINUTES]      replaces them with 4K or 1440p from YouTube; can be stopped and started again at any time
  pictures.py clips FOLDER [MINUTES] [COUNT]   the same for pictures_4k.tsv, as short clips with yt-dlp's own download (works where fetch gets 403); FOLDER holds the local copies side<ID>.webm
State of the fetch: tools/pictures_done.txt (id, width)."""
import sys, os, glob, re, json, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(SITE)
OUT = SITE + '/assets/img/scenes'; LIST = SITE + '/content/pictures.tsv'; DONE = SITE + '/tools/pictures_done.txt'; YT = 'IwZpOZ8rPZg'
LIST4K = SITE + '/content/pictures_4k.tsv'
os.makedirs(OUT, exist_ok=True)
def rows(): return [l.rstrip('\n').split('\t') for l in open(LIST)][1:]
def done(): return dict(l.split() for l in open(DONE)) if os.path.exists(DONE) else {}
def save(im, i):
    for name, size, q in ((i, im.size, 80), (i + '-s', (640, 360), 78)):
        x = im if size == im.size else im.resize(size, Image.LANCZOS); x.save(f'{OUT}/{name}.tmp', 'WEBP', quality=q, method=5); os.replace(f'{OUT}/{name}.tmp', f'{OUT}/{name}.webp')
def grab(src, sec, *opt):
    p = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', *opt, '-ss', str(sec), '-i', src, '-frames:v', '1', '-threads', '2', '-f', 'image2pipe', '-c:v', 'ppm', '-'], capture_output=True, timeout=75)
    if not p.stdout: raise IOError(p.stderr.decode()[-300:])
    from io import BytesIO; return Image.open(BytesIO(p.stdout)).convert('RGB')
def crop(im, c):
    """c = 'x,y,w' as parts of the picture (column crop of content/pictures.tsv); the shape stays 16:9."""
    if not c: return im
    x, y, w = map(float, c.split(',')); W, H = im.size; assert x + w <= 1.001 and y + w <= 1.001, c
    return im.crop((round(x * W), round(y * H), round((x + w) * W), round((y + w) * H)))
def make_list():
    ids = {l.split('\t')[0] for l in open(ROOT + '/_work/scene_times.tsv')}; nay = {e['id'] for e in json.load(open(SITE + '/content/databank.json'))['naytiba']}; seen = {}; bad = 0
    for f in sorted(glob.glob(SITE + '/content/pics/*.tsv')):
        for n, l in enumerate(open(f), 1):
            p = l.rstrip('\n').split('\t')
            if len(p) != 3 or not p[0].isdigit(): print('line?', f, n, l[:80]); bad += 1; continue
            to = [t.strip() for t in p[1].split(',')]
            if any(re.match(r'scene:([1-9]|1[01])\.', t) for t in to) or 'scene:12.1' in to or 'scene:12.2' in to: to = ['enemy:unidentified-naytiba' if t == 'enemy:raven' else t for t in to if t != 'person:raven']
            for t in to:
                k, _, v = t.partition(':')
                if (k == 'scene' and v not in ids) or (k == 'enemy' and v not in nay) or k not in ('scene', 'enemy', 'place', 'person', 'world', 'head'): print('target?', f, n, t); bad += 1
            if p[0] not in seen: seen[p[0]] = (to, p[2].strip().rstrip('.'))
    side = [r for r in rows() if r[0][0] == 'q'] if os.path.exists(LIST) else []  # pictures of the side stories are kept as they are
    with open(LIST, 'w') as o:
        o.write('id\tvideo\tsecond\tcrop\ttargets\tcaption\n')
        for s in seen: o.write(f'i{int(s):05d}\t{YT}\t{s}\t\t{",".join(seen[s][0])}\t{seen[s][1]}\n')
        for r in side: o.write('\t'.join(r) + '\n')
    print(len(seen), 'pictures,', bad, 'errors')
    if bad: sys.exit(1)
def local(video):
    L = [r for r in rows() if not os.path.exists(f'{OUT}/{r[0]}.webp')]
    with ThreadPoolExecutor(10) as e: list(e.map(lambda r: save(grab(video, r[2]), r[0]), L))
    print(len(L), 'cut')
class Video:
    """Reads the index of a WebM file on YouTube, and then only the few megabytes around each second, with yt-dlp's own requests."""
    def __init__(self, yt, fmt):
        import yt_dlp, shutil
        from yt_dlp.networking import Request
        self.y = yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'js_runtimes': {'node': {'path': shutil.which('node')}}}); self.R = Request
        self.f = next(f for f in self.y.extract_info('https://www.youtube.com/watch?v=' + yt, download=False)['formats'] if f['format_id'] == fmt)
        h = self.part(0, 3_000_000); i, p = self.vint(h, 0, True); k, p = self.vint(h, p); i, seg = self.vint(h, p + k, True); k, seg = self.vint(h, seg); self.cues = []; p = seg
        while not self.cues:
            i, q = self.vint(h, p, True); k, q = self.vint(h, q)
            if i == 0x1C53BB6B:
                for _, a, b in self.kids(h, q, q + k):
                    t = pos = None
                    for j, c, d in self.kids(h, a, b):
                        if j == 0xB3: t = int.from_bytes(h[c:d])
                        if j == 0xB7: pos = next(int.from_bytes(h[g:e]) for w, g, e in self.kids(h, c, d) if w == 0xF1)
                    self.cues.append((t / 1000, seg + pos))
            p = q + k
        self.first = h[:self.cues[0][1]]
    def part(self, a, b): return self.y.urlopen(self.R(self.f['url'], headers={**self.f['http_headers'], 'Range': f'bytes={a}-{"" if b is None else b}'})).read()
    @staticmethod
    def vint(b, p, keep=False):
        x = b[p]; k = 1
        while not x & (0x80 >> (k - 1)): k += 1
        v = x if keep else x & ((0x80 >> (k - 1)) - 1)
        for i in range(1, k): v = v << 8 | b[p + i]
        return v, p + k
    def kids(self, b, p, e):
        while p < e: i, q = self.vint(b, p, True); k, q = self.vint(b, q); yield i, q, q + k; p = q + k
    def piece(self, a, b):
        """A small WebM that contains the seconds a to b. After the last point of the index it goes on to the end of the file."""
        n = len(self.cues); j = max(i for i, c in enumerate(self.cues) if c[0] <= max(a, self.cues[0][0])); k = next((i for i in range(j + 1, n) if self.cues[i][0] > b), None)
        return self.first + self.part(self.cues[j][1], None if k is None else self.cues[k][1] - 1)
    @staticmethod
    def frame(webm, sec):
        from io import BytesIO
        x = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-copyts', '-i', '-', '-vf', f'select=gte(t\\,{sec - .001})', '-frames:v', '1', '-threads', '4', '-f', 'image2pipe', '-c:v', 'ppm', '-'], input=webm, capture_output=True, timeout=60)
        return Image.open(BytesIO(x.stdout)).convert('RGB')
def rows4k(): return {p[0]: (p[1], float(p[2])) for p in (l.rstrip('\n').split('\t') for l in open(LIST4K)) if p[0] != 'id'} if os.path.exists(LIST4K) else {}
WAIT = SITE + '/content/pictures_waiting.tsv'  # crops that are too small in the local copy: shown only when their 4K picture is there
def take_in():
    """Moves waiting pictures whose file has arrived into the list."""
    if not os.path.exists(WAIT): return
    W = [l for l in open(WAIT) if l.strip()]; ok = [l for l in W if os.path.exists(f'{OUT}/{l.split(chr(9))[0]}.webp')]
    if ok: open(LIST, 'a').writelines(ok); open(WAIT, 'w').writelines(l for l in W if l not in ok)
def fetch(minutes=9.0):
    """Pictures listed in content/pictures_4k.tsv come from the video named there in 4K, the others in 1440p from the main recording.
    One request after the other: YouTube refuses several at once."""
    end = time.time() + minutes * 60; D = done(); K = rows4k(); jobs = {}; R = rows() + ([l.rstrip('\n').split('\t') for l in open(WAIT) if l.strip()] if os.path.exists(WAIT) else []); C = {r[0]: r[3] for r in R}
    for r in R:
        if r[0] in K and int(D.get(r[0], 0)) < (3840 * float(r[3].split(',')[2]) - 2 if r[3] else 3840): jobs.setdefault((K[r[0]][0], '315'), []).append((r[0], K[r[0]][1]))
        elif r[0] not in K and r[0] not in D: jobs.setdefault((YT, '308'), []).append((r[0], float(r[2])))
    for (yt, fmt), L in jobs.items():
        v = Video(yt, fmt); bad = n = 0; print(yt, len(L), 'waiting', flush=True)
        for i, sec in L:
            if time.time() > end or bad > 2: break
            try:
                im = crop(v.frame(v.piece(sec, sec), sec), C.get(i)); save(im, i); open(DONE, 'a').write(f'{i} {im.width}\n'); bad = 0; n += 1
            except Exception as x: bad += 1; print(i, type(x).__name__, str(x)[:120], flush=True); time.sleep(20)
        print(n, 'fetched,', len(L) - n, 'left')
    take_in()

def clips(folder, minutes=9.0, count=999):
    """A clip starts at some key frame before the wanted second, so the frame is found by comparing it with the local copy. One request after the other; stops at the first refusal."""
    import shutil, tempfile
    from PIL import ImageChops, ImageStat
    end = time.time() + float(minutes) * 60; D = done(); K = rows4k(); W = [l.rstrip('\n').split('\t') for l in open(WAIT) if l.strip()] if os.path.exists(WAIT) else []; n = 0; info = {}
    L = [r for r in rows() + W if r[0] in K and os.path.exists(f'{folder}/side{K[r[0]][0]}.webm') and int(D.get(r[0], 0)) < (3840 * float(r[3].split(',')[2]) - 2 if r[3] else 3840)]; print(len(L), 'waiting', flush=True)
    yt_dlp = [os.path.join(os.path.dirname(sys.executable), 'yt-dlp'), '--js-runtimes', 'node', '--no-playlist', '-q', '--no-warnings']; tmp = tempfile.mkdtemp(prefix='clips-')
    small = lambda im: im.convert('L').resize((160, 90), Image.BILINEAR)
    try:
        for r in L[:int(count)]:
            if time.time() > end: break
            yt, sec = K[r[0]]
            if yt not in info:
                j = subprocess.run([*yt_dlp, '-J', 'https://www.youtube.com/watch?v=' + yt], capture_output=True, text=True, timeout=90)
                if j.returncode: print('refused:', j.stderr[-300:]); break
                info[yt] = f'{tmp}/{yt}.json'; open(info[yt], 'w').write(j.stdout)
            f = f'{tmp}/{r[0]}.webm'; c = subprocess.run([*yt_dlp, '--load-info-json', info[yt], '-f', '315', '--download-sections', f'*{sec}-{sec + .6}', '-o', f], capture_output=True, text=True, timeout=120)
            if c.returncode or not os.path.exists(f): print(r[0], 'refused:', c.stderr[-300:]); break
            ref = small(grab(f'{folder}/side{yt}.webm', sec)); raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', f, '-vf', 'scale=160:90:flags=bilinear,format=gray', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'], capture_output=True, timeout=110).stdout
            diff = [ImageStat.Stat(ImageChops.difference(ref, Image.frombytes('L', (160, 90), raw[k:k + 14400]))).mean[0] for k in range(0, len(raw) - 14399, 14400)]; k = min(range(len(diff)), key=diff.__getitem__)
            if diff[k] > 6: print(r[0], 'no matching frame', round(diff[k], 1), flush=True); os.remove(f); continue
            p = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', f, '-vf', f'select=eq(n\\,{k})', '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'ppm', '-'], capture_output=True, timeout=110).stdout
            from io import BytesIO; im = crop(Image.open(BytesIO(p)).convert('RGB'), r[3]); save(im, r[0]); open(DONE, 'a').write(f'{r[0]} {im.width}\n'); os.remove(f); n += 1; print(r[0], im.width, 'frame', k, 'of', len(diff), 'difference', round(diff[k], 1), flush=True)
    finally: shutil.rmtree(tmp)
    print(n, 'fetched,', len(L) - n, 'left'); take_in()

if __name__ == '__main__':
    a = sys.argv[1]; make_list() if a == 'list' else local(sys.argv[2]) if a == 'local' else clips(*sys.argv[2:]) if a == 'clips' else fetch(*(float(x) for x in sys.argv[2:]))
