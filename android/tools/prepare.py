#!/usr/bin/env python3
"""Unpack the live game archives and lay out one Android flavour per game (assets, icon, permissions)."""
import json, pathlib, re, shutil, sys, tarfile, tempfile
from PIL import Image, ImageDraw, ImageFont
A = pathlib.Path(__file__).resolve().parents[1]; REPO = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else A.parent)
G = json.loads((A/'games.json').read_text())
tmp = pathlib.Path(tempfile.mkdtemp())
for t in sorted(REPO.glob('*.tar.gz')):
    with tarfile.open(t) as f: f.extractall(tmp, filter='data')
pub = tmp/'public'
FONTS = {"family=Barlow+Condensed:wght@600;700&family=Barlow:wght@500;600;700&display=swap": "f1", "family=Black+Ops+One&family=Rajdhani:wght@500;600;700&display=swap": "f2", "family=Black+Ops+One&family=Rajdhani:wght@500;600;700&family=IBM+Plex+Mono:wght@500&display=swap": "f3", "family=Rajdhani:wght@500;600;700&family=IBM+Plex+Mono:wght@400;600&display=swap": "f4"}
HIDE = '<style>a[href="/"]{display:none!important}</style>'  # the website's "All games" links lead nowhere inside an app
def icon(slug, g, size):
    art = {'rumah-api': (0.5,), 'ward-kelabu': (0.5,)}.get(slug)
    if art and (A/'art'/f'{slug}.png').exists(): return Image.open(A/'art'/f'{slug}.png').convert('RGB').resize((size, size), 3)
    S = 432; a, b = [tuple(int(g[k][i:i+2], 16) for i in (1, 3, 5)) for k in ('c1', 'c2')]
    im = Image.new('RGB', (S, S)); d = ImageDraw.Draw(im)
    for y in range(S): d.line([(0, y), (S, y)], fill=tuple(int(a[i]*1.35*(1-y/S)+b[i]*y/S) if a[i]*1.35 < 256 else a[i] for i in range(3)))
    txt = ''.join(w[0] for w in re.findall(r'[A-Za-z]+', g['name']))[:3].upper()
    f = ImageFont.load_default(150 if len(txt) < 3 else 110); d.text((S/2, S/2), txt, font=f, fill='#ffe9b0', anchor='mm', stroke_width=4, stroke_fill='#ffe9b0')
    return im.resize((size, size), 3)
for slug, g in G.items():
    fl = A/'app/src'/slug.replace('-', ''); shutil.rmtree(fl, ignore_errors=True)
    www = fl/'assets/www'; dst = www/'games'/slug; shutil.copytree(pub/'games'/slug, dst); (dst/'card.webp').unlink(missing_ok=True)
    h = (dst/'index.html').read_text(encoding='utf-8')
    fonts = set()
    def font(m):
        q = m.group(1).replace('&amp;', '&'); n = FONTS[q]; fonts.add(n); return f'/lib/{n}.css'
    h = re.sub(r'https://fonts\.googleapis\.com/css2\?([^"\']+)', font, h)
    h = re.sub(r'<link[^>]+rel="?preconnect[^>]*>', '', h)
    three = 'https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js' in h
    h = h.replace('https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js', '/lib/three.r128.min.js')
    h = re.sub(r'<meta property="og:[^>]*>|<link rel="icon"[^>]*>|<link rel="manifest"[^>]*>', '', h)
    h = h.replace('</head>', HIDE + '</head>', 1) if '</head>' in h else HIDE + h
    (dst/'index.html').write_text(h, encoding='utf-8')
    lib = www/'lib'; 
    if three: lib.mkdir(exist_ok=True); shutil.copy(pub/'lib/three.r128.min.js', lib)
    for n in fonts:
        (lib/'f').mkdir(parents=True, exist_ok=True); css = (pub/'lib'/f'{n}.css').read_text(); (lib/f'{n}.css').write_text(css)
        for w in set(re.findall(r'/lib/f/([\w.-]+woff2)', css)): shutil.copy(pub/'lib/f'/w, lib/'f')
    if 'src="/shim.js"' in h: shutil.copy(pub/'shim.js', www)
    res = fl/'res'
    for dpi, n in (('mdpi', 108), ('hdpi', 162), ('xhdpi', 216), ('xxhdpi', 324), ('xxxhdpi', 432)):
        p = res/f'mipmap-{dpi}'; p.mkdir(parents=True); icon(slug, g, n).save(p/'ic_art.png')
    (res/'mipmap-anydpi').mkdir(); (res/'mipmap-anydpi/ic_launcher.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android"><background android:drawable="@mipmap/ic_art"/><foreground android:drawable="@android:color/transparent"/></adaptive-icon>\n')
    (res/'values').mkdir(); (res/'values/colors.xml').write_text(f'<?xml version="1.0" encoding="utf-8"?>\n<resources><color name="splash">{g["c2"]}</color></resources>\n')
    if g['online']: (fl/'AndroidManifest.xml').write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android"><uses-permission android:name="android.permission.INTERNET"/></manifest>\n')
    left = sorted(set(re.findall(r'(?:src|href)="(https?://[^"]+)"', h)))
    print(f'{slug:21} {sum(f.stat().st_size for f in www.rglob("*") if f.is_file())/1e6:5.1f} MB  web links left: {left}')
shutil.rmtree(tmp)
