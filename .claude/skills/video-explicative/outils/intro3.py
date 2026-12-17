#!/usr/bin/python3
# Format « 3 faits » (FORMAT-3-FAITS.md) : l'INTRO d'un seul tenant, sans temps mort (demande d'Alexis, 17/12/2026).
#   /usr/bin/python3 -I intro3.py <travail> [<travail>/intro.json]
# Déroulé (plans globaux p1–p4, toujours découpés ainsi pour soustitres.py et assembler.sh) :
#   p1 : la bande 1 (fait 1) entre de la DROITE en glissant (léger dépassement), la voix pose la question 1 ;
#   p2 : la bande 1 s'assombrit, la bande 2 entre de la GAUCHE ; question 2 ;
#   p3 : la bande 2 s'assombrit, la bande 3 entre de la DROITE ; question 3 ;
#   p4 : « Bouge pas, on y répond » : tout se rallume (petit éclat), puis la bande 1 s'agrandit jusqu'au plein écran
#        (zoom sur le fait 1) ; coupe franche vers p5.
# Bandes = recadrages 1080 × 626 (y 827–1453) des rendus muets des teasers out/p1..p3/pN.mp4, joués depuis « debut » puis en
# aller-retour sur leurs 0,6 dernières secondes. Voix : un extrait de chaque voix/pN.mp3 d'origine (« de » → « a », sans relance
# d'ElevenLabs), précédé de « avance » s de silence ; la durée du plan = avance + extrait + « queue ».
# intro.json : {"sources": {"1": 0.0, "2": 0.3, "3": 1.5},
#               "voix": {"1": [de, a], …, "4": [de, a]}, "avance": {"1": 0.1, …}, "queue": {"1": 0.06, …, "4": 0.45},
#               "origine": "avant_intro"}   (dossier, dans <travail>, des voix/pN.mp3 et pN.json d'origine — jamais écrasés)
# Écrit : voix/p1..p4.mp3 et .json (mots recalés), durees.json (p1–p4), out/pN/pN_final.mp4 (+ planche, verifier.sh) ;
# ne touche pas aux rendus muets out/p1..p3/pN.mp4 (le triptyque des relances les relit).
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ICI = os.path.dirname(os.path.abspath(__file__))
W_, H_, FPS = 1080, 1920, 30
BH, CY = 626, 827
YS = [7, 647, 1287]
FOND = np.array([3, 10, 22], np.float32)
OR = (201, 164, 68)
SOMBRE = 0.42
ENTREE = 0.28          # s : glissement d'entrée d'une bande
ZOOM = 0.5             # s : agrandissement final de la bande 1


def ease_out_back(u, k=1.4):
    u = min(max(u, 0.0), 1.0) - 1
    return 1 + (k + 1) * u ** 3 + k * u ** 2


def smooth(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def lire(src, crop):
    """Toutes les images d'un mp4 en uint8 (N, h, 1080, 3) ; crop = (y, h) ou None."""
    vf = ['-vf', f'crop=1080:{crop[1]}:0:{crop[0]}'] if crop else []
    h = crop[1] if crop else H_
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src] + vf + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, W_, 3)


def indice(n, t):
    """Image source à l'instant t (s) : lecture puis aller-retour sur les 0,6 dernières secondes."""
    f = int(round(t * FPS))
    if f < n: return max(f, 0)
    L = min(18, n - 1); k = (f - (n - 1)) % (2 * L)
    return (n - 1) - k if k <= L else (n - 1) - (2 * L - k)


def badges():
    f = ImageFont.truetype(os.path.join(ICI, 'polices', 'InterDisplay-Black.otf'), 64)
    out = []
    for k in (1, 2, 3):
        im = Image.new('RGBA', (112, 112), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.ellipse((4, 4, 108, 108), fill=(19, 51, 93, 255), outline=OR + (255,), width=6)
        w = d.textlength(str(k), font=f); d.text(((112 - w) / 2, 14), str(k), font=f, fill=(255, 255, 255, 255))
        out.append(im)
    return out


def cases(bad):
    """Cases 2 et 3 en attente : panneau bleu nuit, grand « ? » doré, pastille du numéro (annonce la suite, pas d'écran vide)."""
    f = ImageFont.truetype(os.path.join(ICI, 'polices', 'InterDisplay-Black.otf'), 300)
    out = {}
    for k in (1, 2):
        im = Image.new('RGBA', (W_, BH), (11, 26, 48, 255)); d = ImageDraw.Draw(im)
        for i in range(0, W_ + BH, 46): d.line([(i, 0), (i - BH, BH)], fill=(16, 36, 64, 255), width=14)
        w = d.textlength('?', font=f); d.text(((W_ - w) / 2, BH / 2 - 190), '?', font=f, fill=OR + (255,))
        im.alpha_composite(bad[k].resize((112, 112)), (24, 20))
        out[k] = np.asarray(im.convert('RGB'), np.float32)
    return out


def coller(img, badge, x, y, s):
    if s <= 0.02: return
    b = badge.resize((max(2, int(112 * s)), max(2, int(112 * s))), Image.LANCZOS)
    img.alpha_composite(b, (int(x + 56 - b.width / 2), int(y + 56 - b.height / 2)))


def main():
    W = os.path.abspath(sys.argv[1])
    cfg = json.load(open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(W, 'intro.json')))
    org = os.path.join(W, cfg.get('origine', 'avant_intro'))
    # --- voix : extraits, durées des 4 plans
    durs, mots = {}, {}
    for n in (1, 2, 3, 4):
        de, a = cfg['voix'][str(n)]; av, q = cfg['avance'][str(n)], cfg['queue'][str(n)]
        img = math.ceil((av + (a - de) + q) * FPS - 1e-6); durs[n] = img
        d = img / FPS
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(org, f'p{n}.mp3'), '-af',
                        f'atrim={de}:{a},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,afade=t=out:st={a - de - 0.03:.3f}:d=0.03,'
                        f'adelay={int(av * 1000)}:all=1,apad=whole_dur={d:.4f},atrim=0:{d:.4f}', '-b:a', '192k',
                        os.path.join(W, 'voix', f'p{n}.mp3')], check=True)
        j = json.load(open(os.path.join(org, f'p{n}.json'), encoding='utf-8'))
        j['mots'] = [[w, round(t0 - de + av, 3), round(min(t1, a) - de + av, 3)] for w, t0, t1 in j['mots'] if t0 >= de - 0.02 and t0 < a]
        j['duree'] = round(d, 3); mots[n] = j['mots']
        json.dump(j, open(os.path.join(W, 'voix', f'p{n}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    dj = json.load(open(os.path.join(W, 'durees.json')))
    for n in (1, 2, 3, 4): dj['images'][n - 1] = durs[n]; dj['durees'][n - 1] = round(durs[n] / FPS, 4)
    dj['debuts'] = [round(sum(dj['durees'][:i]), 3) for i in range(len(dj['durees']))]; dj['total'] = round(sum(dj['durees']), 3)
    json.dump(dj, open(os.path.join(W, 'durees.json'), 'w'), indent=1)
    T = [0.0]
    for n in (1, 2, 3, 4): T.append(T[-1] + durs[n] / FPS)       # débuts des plans p1..p4, puis fin
    total = sum(durs.values())
    print('intro :', {n: round(durs[n] / FPS, 2) for n in durs}, f'= {total / FPS:.2f} s')
    # --- sources
    plein1 = lire(os.path.join(W, 'out', 'p1', 'p1.mp4'), None)
    bandes = [plein1[:, CY:CY + BH]] + [lire(os.path.join(W, 'out', f'p{k}', f'p{k}.mp4'), (CY, BH)) for k in (2, 3)]
    deb = [float(cfg['sources'][str(k)]) for k in (1, 2, 3)]
    bad = badges()
    entree = [T[0] - 0.12, T[1], T[2]]; sens = [1, -1, 1]   # la bande 1 est déjà à moitié entrée sur la 1re image
    attente = cases(bad)                  # 1 : arrive de la droite
    t_zoom = T[4] - ZOOM - 0.02
    # --- encodeurs : un par plan
    enc, cur = None, 0
    bornes = [0, durs[1], durs[1] + durs[2], durs[1] + durs[2] + durs[3], total]
    for f in range(total):
        if f == bornes[cur]:
            if enc: enc.stdin.close(); enc.wait()
            n = cur + 1; os.makedirs(os.path.join(W, 'out', f'p{n}'), exist_ok=True)
            enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1920', '-r', '30',
                                    '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium',
                                    '-movflags', '+faststart', os.path.join(W, 'out', f'p{n}', f'p{n}_intro.mp4')], stdin=subprocess.PIPE)
            cur += 1
        t = f / FPS
        img = np.empty((H_, W_, 3), np.float32); img[:] = FOND
        z = smooth((t - t_zoom) / ZOOM)                                # 0 → 1 : agrandissement de la bande 1
        # filets dorés (présents dès que la bande du dessous est entrée), poussés vers le bas par le zoom
        y_bas1 = YS[0] + BH + z * (H_ - YS[0] - BH)
        for k in (1, 2):
            if t < entree[k] + ENTREE: img[YS[k]:YS[k] + BH] = attente[k]
        for k in range(3):
            if t < entree[k]: continue
            u = ease_out_back((t - entree[k]) / ENTREE)
            dx = int(round(sens[k] * (1 - u) * W_))
            ts = t - entree[k] + deb[k]
            # luminosité : s'assombrit quand la bande suivante entre (bande 3 : au début de p4), tout se rallume avec un éclat en p4
            lum = 1.0
            fin_k = entree[k + 1] if k < 2 else T[3]
            if t >= fin_k: lum = 1 - (1 - SOMBRE) * smooth((t - fin_k) / 0.2)
            if t >= T[3] + 0.12:
                r = smooth((t - T[3] - 0.12) / 0.18); lum = lum + (1 - lum) * r
                lum *= 1 + 0.18 * math.exp(-((t - T[3] - 0.32) / 0.12) ** 2)
            if k == 0 and z > 0:                                       # bande 1 : la fenêtre s'ouvre jusqu'au plein écran
                h = int(round(BH + z * (H_ - BH))); ys = int(round(CY * (1 - z))); yd = int(round(YS[0] * (1 - z)))
                src = plein1[indice(len(plein1), ts)][ys:ys + h]
                img[yd:yd + h] = src * lum
                continue
            y = YS[k] if k == 0 else int(round(YS[k] + z * (H_ - YS[0] - BH + 40)))
            if y >= H_: continue
            src = bandes[k][indice(len(bandes[k]), ts)].astype(np.float32) * lum
            hh = min(BH, H_ - y)
            x0, x1 = max(0, dx), min(W_, W_ + dx)
            if x1 > x0: img[y:y + hh, x0:x1] = src[:hh, x0 - dx:x1 - dx]
        for yy in (640, 1280):
            yy2 = int(round(yy + z * (H_ - YS[0] - BH + 40)))
            if yy2 < H_: img[yy2:yy2 + 3] = OR
        out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')
        for k in range(3):                                             # pastilles 1 2 3 : pop à l'entrée, s'effacent au zoom
            if t < entree[k] + 0.12 or z >= 1: continue
            s = ease_out_back((t - entree[k] - 0.12) / 0.22, 2.2) * (1 - z)
            y = YS[k] if k == 0 else YS[k] + z * (H_ - YS[0] - BH + 40)
            coller(out, bad[k], 24, y + 20, s)
        enc.stdin.write(out.convert('RGB').tobytes())
    enc.stdin.close(); enc.wait()
    # --- son de chaque plan : glissements d'entrée, éclat, zoom ; puis voix (mux de sfx_lib), planche, verifier
    sons = {1: "m.glisse(0.0, 0.26, 0.6, 0.0, db=-30)\nm.objet_pose(%.2f, 0.0, db=-30)\n" % max(0.0, 0.34 - deb[0]),
            2: "m.glisse(0.0, 0.26, -0.6, 0.0, db=-30)\n",
            3: "m.glisse(0.0, 0.26, 0.6, 0.0, db=-30)\n",
            4: "m.apparition(0.12, 0.0, db=-31)\nm.glisse(%.2f, %.2f, 0.0, 0.0, db=-31)\n" % (t_zoom - T[3], t_zoom - T[3] + ZOOM)}
    code = 0
    for n in (1, 2, 3, 4):
        d = os.path.join(W, 'intro', f'p{n}'); os.makedirs(d, exist_ok=True)
        json.dump({'plan': n, 'duree': durs[n] / FPS, 'debut': T[n - 1], 'images': durs[n]}, open(os.path.join(d, 'duree.json'), 'w'))
        subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import Mix\nm = Mix(seed=%d)\n" % n
                        + sons[n] + "m.write('sfx.wav')\n", ICI], cwd=d, check=True)
        v = os.path.join(W, 'out', f'p{n}')
        subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import mux; mux(*sys.argv[2:])", ICI,
                        os.path.join(v, f'p{n}_intro.mp4'), os.path.join(d, 'sfx.wav'), os.path.join(v, f'p{n}_final.mp4'),
                        os.path.join(W, 'voix', f'p{n}.mp3')], cwd=d, check=True)
        r = subprocess.run([os.path.join(ICI, 'verifier.sh'), os.path.join(v, f'p{n}_final.mp4')], cwd=d, capture_output=True, text=True)
        print(f'p{n} :', ' | '.join(l for l in r.stdout.splitlines() if not l.startswith('OK')) or 'verifier OK'); code |= r.returncode
    sys.exit(code)


if __name__ == '__main__':
    main()
