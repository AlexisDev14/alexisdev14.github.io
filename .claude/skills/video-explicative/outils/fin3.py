#!/usr/bin/python3
"""Format « 3 faits » : plan de FIN festif (20/12/2026), sans voix.

  /usr/bin/python3 -I fin3.py <travail> <N> --depuis P [--duree 4.0] [--revanche oui]

La fin de l'anecdote 3 se rétracte dans sa bande ; les deux autres bandes glissent à leur place, assombries, avec leur titre et
leur tampon rouge (intro.json). Puis, une par une (1, 2, 3), au rythme de trois notes montantes : la coche dorée s'abat, la bande
se rallume et tressaute, le tampon se décroche et tombe. À la troisième, pluie d'éclats dorés jusqu'à la fin (le fondu vers la
conclusion Clark, FONDU_CONCLUSION, se fait par-dessus). N = numéro du plan de fin (nouveau plan : durees.json est complété).
"""
import json, math, os, subprocess, sys
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ICI)
import numpy as np
from PIL import Image, ImageDraw
from enseignes import Titre, Tampon, coller as coller_np, transformer
from intro3 import TITRE_Y, bords, reflet, eclat, W_, H_, FPS, BH, CY, YS, FOND, OR, ease_out_back, smooth, lire, indice, badges
from transition3 import coche

RETRACT, SOMBRE = 0.55, 0.40
COUPS = [1.00, 1.55, 2.10]                                  # impact de chaque coche (s)
NOTES = [783.99, 987.77, 1318.51]                           # sol, si, mi


class Pluie:
    """Éclats dorés : paillettes rectangulaires qui tournoient en tombant, quelques étoiles qui scintillent."""
    def __init__(self, n=300):
        r = np.random.default_rng(11)
        self.p = [(r.uniform(-20, W_ + 20), r.uniform(0, 1.2), r.uniform(850, 1500), r.uniform(9, 21), r.uniform(4, 10), r.uniform(0, 6.3), r.uniform(5, 12),
                   r.uniform(18, 60), int(r.integers(0, 4))) for _ in range(n)]
        self.c = [(255, 224, 130), (226, 178, 70), (255, 244, 206), (190, 138, 40)]

    def dessiner(self, out, u):
        if u < 0: return
        d = ImageDraw.Draw(out)
        for x, t0, v, L, l, ph, w, amp, c in self.p:
            a = u - t0
            if a < 0: continue
            y = -30 + v * a; xx = x + amp * math.sin(1.9 * a + ph)
            if y > H_ + 30: continue
            f = math.cos(w * a + ph); an = ph + 1.6 * a; ca, sa = math.cos(an), math.sin(an); h = max(1.2, l * abs(f))
            col = self.c[c]; k = 0.72 + 0.28 * abs(f); col = tuple(int(q * k) for q in col) if f < 0.8 else (255, 252, 232)
            d.polygon([(xx + sx * L * ca - sy * h * sa, y + sx * L * sa + sy * h * ca) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], fill=col + (255,))


def main():
    a = sys.argv[1:]; W, N = os.path.abspath(a[0]), int(a[1]); opt = dict(zip(a[2::2], a[3::2]))
    P = int(opt['--depuis']); images = round(float(opt.get('--duree', 4.0)) * FPS); D = images / FPS
    dj = json.load(open(os.path.join(W, 'durees.json')))
    for c in ('images', 'durees'):
        while len(dj[c]) < N: dj[c].append(0)
    dj['images'][N - 1] = images; dj['durees'][N - 1] = round(D, 4)
    dj['debuts'] = [round(sum(dj['durees'][:i]), 3) for i in range(len(dj['durees']))]; dj['total'] = round(sum(dj['durees']), 3)
    json.dump(dj, open(os.path.join(W, 'durees.json'), 'w'), indent=1)
    pdir = os.path.join(W, f'p{N}'); odir = os.path.join(W, 'out', f'p{N}'); os.makedirs(pdir, exist_ok=True); os.makedirs(odir, exist_ok=True)
    subprocess.run(['python3', '-I', os.path.join(ICI, 'duree.py'), W, pdir, f'p{N}'], capture_output=True, check=True)
    cfg = json.load(open(os.path.join(W, 'intro.json'), encoding='utf-8'))
    titres = [Titre(*x) for x in cfg['titres']]; tamp = [Tampon(x[0], angle=(-8, -6, -9)[i]) for i, x in enumerate(cfg.get('tampons', []))]
    der = lire(os.path.join(W, 'out', f'p{P}', f'p{P}.mp4'), None)[-1].astype(np.float32)
    bandes = [lire(os.path.join(W, 'out', f'p{k}', f'p{k}.mp4'), (CY, BH)) for k in (1, 2, 3)]
    deb = [float(cfg['sources'][str(k)]) for k in (1, 2, 3)]
    bad, ch, pluie = badges(), coche(), Pluie()
    muet = os.path.join(odir, f'p{N}.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W_}x{H_}', '-r', '30', '-i', '-',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', muet], stdin=subprocess.PIPE)
    for f in range(images):
        t = f / FPS; img = np.empty((H_, W_, 3), np.float32); img[:] = FOND; r = smooth(t / RETRACT); L = []
        for k in range(3):
            u = t - COUPS[k]
            dx = 0
            if k < 2:
                e = (t - 0.12 - 0.09 * k) / 0.4
                if e <= 0: continue
                dx = int(round((1 if k == 0 else -1) * (1 - ease_out_back(e, 1.2)) * W_))
            elif t < RETRACT: continue
            src = bandes[k][indice(len(bandes[k]), deb[k] + t)].astype(np.float32); lum = SOMBRE
            if k == 2:
                q = smooth((t - RETRACT) / 0.3); src = der[CY:CY + BH] * (1 - q) + src * q; lum = 1 - (1 - SOMBRE) * q
            if u >= 0: lum = SOMBRE + (1 - SOMBRE) * smooth(u / 0.14); lum *= 1 + 0.30 * math.exp(-((u - 0.08) / 0.10) ** 2)
            choc = 13 * math.exp(-9 * u) * math.cos(50 * u) if 0 <= u < 0.45 else 0.0
            if abs(choc) > 0.3:
                e_ = 1.05; src = np.asarray(Image.fromarray(np.clip(src, 0, 255).astype(np.uint8)).transform((W_, BH), Image.AFFINE,
                    (1 / e_, 0, W_ / 2 * (1 - 1 / e_), 0, 1 / e_, BH / 2 * (1 - 1 / e_) - choc), Image.BILINEAR), np.float32)
            x0, x1 = max(0, dx), min(W_, W_ + dx); y = YS[k]; hh = min(BH, H_ - y)
            if x1 > x0: img[y:y + hh, x0:x1] = src[:hh, x0 - dx:x1 - dx] * lum
            if 0.05 < u < 0.7: reflet(img, y, (u - 0.05) / 0.65, 0.28)
            L.append((k, dx, y, lum, u))
        if r < 1:
            h = int(round(H_ + r * (BH - H_))); ys = int(round(r * CY)); yd = int(round(r * YS[2])); h = min(h, H_ - yd)
            img[yd:yd + h] = der[ys:ys + h]; bords(img, yd, h, math.sin(math.pi * min(1.0, r * 1.15)) if r > 0 else 0)
        for yy in (640, 1280): img[yy:yy + 3] = img[yy:yy + 3] * (1 - r) + np.array(OR, np.float32) * r
        for k, dx, y, lum, u in L:
            t0 = 0.45 + 0.1 * k if k < 2 else RETRACT + 0.05
            if t < t0: continue
            tt = titres[k]; spr = tt.image(t - t0)
            coller_np(img, spr, 1040 - tt.larg / 2 + dx, y + TITRE_Y[tt.style] + tt.dy, max(lum, 0.65), 1.0, (y, y + BH))
            if k < len(tamp):                                      # le tampon attend, puis se décroche et tombe quand la coche s'abat
                T_ = tamp[k]; al = smooth((t - t0) / 0.2)
                if u < 0: T_.poser(img, 9.0, 640 + dx, y + 400, 0.8, (y, y + BH), None, al)
                elif u < 0.7:
                    s = transformer(T_.base, 1.0, T_.angle - 70 * u); coller_np(img, s, 640 - 160 * u, y + 400 - 240 * u + 1900 * u * u, 1.0, 1.0, (y, y + BH))
        out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')
        for k in range(3):
            s = ease_out_back((t - 0.42 - 0.08 * k) / 0.25, 2.0); y = YS[k]
            if s > 0.02:
                b = bad[k].resize((max(2, int(112 * s)),) * 2, Image.LANCZOS); out.alpha_composite(b, (int(80 - b.width / 2), int(y + 76 - b.height / 2)))
        pluie.dessiner(out, t - COUPS[2] - 0.05)
        for k in range(3):                                          # coches : tombent de 2,6×, impact à COUPS[k]
            q = (t - COUPS[k] + 0.14) / 0.14; u = t - COUPS[k]; y = YS[k]
            if q < 0: continue
            c = 2.6 - 1.6 * q * q if q < 1 else 1 + 0.10 * math.exp(-8 * u) * math.cos(30 * u)
            if t > COUPS[2] + 0.45: v = t - COUPS[2] - 0.45 - 0.09 * k; c *= 1 + 0.07 * max(0, math.sin(2 * math.pi * 1.1 * v)) * (v > 0)
            cc = ch.resize((max(2, int(190 * c)),) * 2, Image.LANCZOS)
            if q < 1: cc.putalpha(cc.getchannel('A').point(lambda p: int(p * min(1, 0.3 + q))))
            out.alpha_composite(cc, (max(0, int(870 - cc.width / 2)), max(0, int(y + 420 - cc.height / 2))) ) if 870 + cc.width / 2 < W_ + 400 else None
            eclat(out, 870, y + 420, u / 0.55)
        enc.stdin.write(out.convert('RGB').tobytes())
    enc.stdin.close(); enc.wait()
    sons = f"m.glisse(0.0, {RETRACT}, 0.0, 0.0, db=-31)\n" + ''.join(
        f"m.tampon({c}, db=-28)\nm.note({c + 0.01:.2f}, {n}, db=-25)\nm.papier({c + 0.12:.2f}, db=-36)\n" for c, n in zip(COUPS, NOTES))
    sons += f"m.note({COUPS[2] + 0.02:.2f}, 1567.98, db=-29)\nm.note({COUPS[2] + 0.10:.2f}, 1975.53, db=-30)\n"
    sons += ''.join(f"m.note({COUPS[2] + 0.35 + 0.17 * i:.2f}, {fr}, db={-37 - i * 0.5}, pan={(-0.5, 0.5)[i % 2]})\n" for i, fr in enumerate((2637, 3136, 2349, 3520, 2637, 3951)))
    subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import Mix\nm = Mix(seed=%d)\n" % N + sons + "m.write('sfx.wav')\n", ICI], cwd=pdir, check=True)
    final = os.path.join(odir, f'p{N}_final.mp4')
    subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import mux; mux(*sys.argv[2:])", ICI, muet, os.path.join(pdir, 'sfx.wav'), final], cwd=pdir, check=True)
    subprocess.run([os.path.join(ICI, 'planche.sh'), final, os.path.join(odir, 'planche.png')], capture_output=True)
    sys.exit(subprocess.run([os.path.join(ICI, 'verifier.sh'), final], cwd=pdir).returncode)


if __name__ == '__main__':
    main()
