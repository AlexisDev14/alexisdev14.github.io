#!/usr/bin/env python3
"""Adoucit les coupes internes des anecdotes (format « 3 faits ») sans toucher au son ni aux durées.

  /usr/bin/python3 -I fondus3.py <travail> <entrée.mp4> <sortie.mp4> [plan.json]

Le vrai défaut des coupes : chaque plan a son propre cadrage (le théâtre est 7 à 12 % plus grand ou plus petit d'un plan à
l'autre), donc le rideau « saute » à chaque coupe. Pour chaque coupe pN → pN+1 :
  1. raccord caméra : le cadrage du théâtre est mesuré sur la dernière image de pN et la première de pN+1 (échelle + décalage,
     sur le cadre de scène seulement) ; la caméra glisse doucement (0,8 s, toujours en avant, jamais de bord noir) pour que le
     rideau soit exactement au même endroit des deux côtés de la coupe — avant la coupe si pN+1 est plus serré, après sinon ;
  2. passage, selon plan.json (défaut <travail>/fondus.json, clé N = coupe pN → pN+1) :
     - fondu : fondu enchaîné court (0,4 s) — même lieu, l'action continue ;
     - lieu  : fondu un peu plus long (0,6 s) avec une légère baisse de lumière (−18 %) — changement de décor ;
     - net   : coupe franche, mais sur un cadrage identique (aucun saut de rideau) — pour le rythme, sur une chute ;
     toute coupe absente du plan est traitée en « net ».
Les mesures de cadrage sont gardées dans <travail>/cadrages.json (recalculées si absentes).
Les images de part et d'autre de la coupe sont figées pour le mélange (la voix garde exactement son calage).
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image

W_, H_ = 1080, 1920
PASSAGE = {'fondu': (6, 0.0), 'lieu': (9, 0.15), 'noir': (9, 0.15), 'net': (0, 0.0)}   # (images de chaque côté, baisse de lumière)
CAMERA = 24                                                                           # images du glissement de caméra
R = 4                                                                                 # réduction pour la mesure


def smooth(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def nb_images(f):
    r = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames',
                        '-of', 'csv=p=0', f], capture_output=True, text=True, check=True)
    return int(r.stdout.strip())


def image(f, derniere=False):
    a = (['-sseof', '-0.2', '-i', f] if derniere else ['-i', f, '-frames:v', '1'])
    r = subprocess.run(['ffmpeg', '-v', 'error'] + a + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
    fr = np.frombuffer(r.stdout, np.uint8).reshape(-1, H_, W_, 3)
    return fr[-1] if derniere else fr[0]


def warp(im, s, dx, dy, taille=(W_, H_)):
    """Agrandit im de s autour du centre puis décale de (dx, dy). im : uint8 (H, W, 3) ou float (H, W)."""
    if abs(s - 1) < 1e-4 and abs(dx) < 0.05 and abs(dy) < 0.05: return im
    w, h = taille; cx, cy = w / 2, h / 2
    pil = Image.fromarray(im)
    out = pil.transform((w, h), Image.AFFINE, (1 / s, 0, cx - (cx + dx) / s, 0, 1 / s, cy - (cy + dy) / s), Image.BICUBIC)
    return np.asarray(out)


def borne(s, dx, dy):
    """Décalage limité pour qu'un agrandissement s ≥ 1 ne découvre jamais de bord."""
    mx, my = max(0.0, (s - 1) * W_ / 2), max(0.0, (s - 1) * H_ / 2)
    return min(max(dx, -mx), mx), min(max(dy, -my), my)


# ---------------------------------------------------------------------------------------------------------- mesure du cadrage
def mesurer(A, B):
    """(s, dx, dy) tels que warp(B, s, dx, dy) ≈ A, mesurés sur le cadre de scène (bords de l'image)."""
    w, h = W_ // R, H_ // R
    petit = lambda im: np.asarray(Image.fromarray(im).convert('L').resize((w, h), Image.BILINEAR), np.float32)
    a, b = petit(A), petit(B)
    yy, xx = np.mgrid[0:h, 0:w]
    anneau = ((yy < h * 0.16) | (yy > h * 0.80) | (xx < w * 0.12) | (xx > w * 0.88)).astype(np.float32)
    plein = np.full((h, w), 255, np.float32)
    def ecart(s, dx, dy):
        wb = Image.fromarray(b).transform((w, h), Image.AFFINE, (1 / s, 0, w / 2 - (w / 2 + dx) / s, 0, 1 / s, h / 2 - (h / 2 + dy) / s), Image.BILINEAR)
        wm = Image.fromarray(plein).transform((w, h), Image.AFFINE, (1 / s, 0, w / 2 - (w / 2 + dx) / s, 0, 1 / s, h / 2 - (h / 2 + dy) / s), Image.BILINEAR)
        mm = anneau * (np.asarray(wm) > 250)
        return (np.abs(np.asarray(wb, np.float32) - a) * mm).sum() / max(mm.sum(), 1)
    best = (ecart(1, 0, 0), 1.0, 0.0, 0.0); e0 = best[0]
    for s in np.arange(0.84, 1.20, 0.01):
        for dy in range(-12, 13, 3):
            for dx in range(-6, 7, 3):
                v = ecart(s, dx, dy)
                if v < best[0]: best = (v, s, dx, dy)
    _, s0, x0, y0 = best
    for s in np.arange(s0 - 0.012, s0 + 0.0121, 0.003):
        for dy in np.arange(y0 - 2, y0 + 2.1, 0.5):
            for dx in np.arange(x0 - 2, x0 + 2.1, 0.5):
                v = ecart(s, dx, dy)
                if v < best[0]: best = (v, s, dx, dy)
    v, s, dx, dy = best
    if v > 0.8 * e0: return 1.0, 0.0, 0.0, e0, v          # rien de mieux qu'à l'identique : pas de mouvement de caméra
    return float(s), float(dx * R), float(dy * R), e0, v


def main():
    W, src, dst = sys.argv[1:4]
    plan = json.load(open(sys.argv[4] if len(sys.argv) > 4 else os.path.join(W, 'fondus.json')))
    n_plans = len(json.load(open(os.path.join(W, 'durees.json')))['images'])
    fins, cumul = {}, 0
    for n in range(1, n_plans + 1):
        cumul += nb_images(os.path.join(W, 'out', f'p{n}', f'p{n}_final.mp4')); fins[n] = cumul
    # position réelle des coupes dans la vidéo montée (l'assemblage peut la décaler d'une image)
    pr = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-vf', 'scale=135:240,format=gray', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    saut, prec = [0.0], None                                   # lu image par image : la vidéo entière ne tient pas en mémoire
    while True:
        b = pr.stdout.read(240 * 135)
        if len(b) < 240 * 135: break
        g = np.frombuffer(b, np.uint8).astype(np.int16)
        if prec is not None: saut.append(float(np.abs(g - prec).mean()))
        prec = g
    pr.wait(); saut = np.array(saut)
    f_cad = os.path.join(W, 'cadrages.json')
    cad = json.load(open(f_cad)) if os.path.exists(f_cad) else {}
    coupes = {}
    for k, mode in plan.items():
        n = int(k)
        if mode not in PASSAGE: raise SystemExit(f'mode inconnu pour la coupe {k} : {mode}')
        A = image(os.path.join(W, 'out', f'p{n}', f'p{n}_final.mp4'), derniere=True)
        B = image(os.path.join(W, 'out', f'p{n + 1}', f'p{n + 1}_final.mp4'))
        if k not in cad:
            s, dx, dy, e0, e1 = mesurer(A, B); cad[k] = {'s': s, 'dx': dx, 'dy': dy, 'ecart_avant': round(float(e0), 1), 'ecart_apres': round(float(e1), 1)}
            json.dump(cad, open(f_cad, 'w'), indent=1)
        m = cad[k]; s, dx, dy = m['s'], m['dx'], m['dy']
        c = fins[n] - 4 + int(np.argmax(saut[fins[n] - 4:fins[n] + 5]))
        if s >= 1:          # pN+1 plus large : on part serré (cadrage de pN) et la caméra recule doucement après la coupe
            dx, dy = borne(s, dx, dy); cote = 'apres'; p, q = s, (dx, dy)          # A ≈ warp(B, p, q)
        else:               # pN+1 plus serré : la caméra avance doucement sur pN avant la coupe
            p = 1 / s; q = borne(p, -dx / s, -dy / s); cote = 'avant'             # B ≈ warp(A, p, q)
        coupes[c] = dict(mode=mode, A=A, B=B, p=p, q=q, cote=cote, n=n)
        print(f'coupe p{n} → p{n + 1} (image {c}) : {mode:5s} caméra {cote} ×{p:.3f} ({q[0]:+.0f}, {q[1]:+.0f})  '
              f'écart de cadre {m["ecart_avant"]} → {m["ecart_apres"]}')
    # fenêtres : le fondu occupe la pause ajoutée par respirer3.py, juste avant la coupe ([c − 2h, c)) ; la caméra avance
    # avant le fondu (côté « avant ») ou recule après la coupe (côté « apres ») ; raccourcie si deux coupes sont trop proches
    cs = sorted(coupes)
    for i, c in enumerate(cs):
        h = PASSAGE[coupes[c]['mode']][0]; L = CAMERA
        if coupes[c]['cote'] == 'avant' and i > 0: L = min(L, max(6, (c - cs[i - 1]) // 2 - 2 * h))
        if coupes[c]['cote'] == 'apres' and i + 1 < len(cs): L = min(L, max(6, (cs[i + 1] - c) // 2))
        coupes[c]['L'] = L; coupes[c]['h'] = h
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W_}x{H_}', '-r', '30', '-i', '-',
                            '-i', src, '-map', '0:v', '-map', '1:a', '-c:a', 'copy', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
    taille = W_ * H_ * 3; i = 0
    while True:
        buf = dec.stdout.read(taille)
        if len(buf) < taille: break
        for c in cs:
            k = coupes[c]; h, L = k['h'], k['L']
            debut, fin = (c - 2 * h - L, c) if k['cote'] == 'avant' else (c - 2 * h, c + L)
            if not debut <= i < fin: continue
            fr = np.frombuffer(buf, np.uint8).reshape(H_, W_, 3)
            p, (qx, qy) = k['p'], k['q']
            cote_b = None
            if k['cote'] == 'apres':                     # A ≈ warp(B, p, q) : B part au cadrage de A puis la caméra recule
                if i < c:
                    cote_a = fr
                    if h: cote_b = warp(k['B'], p, qx, qy)
                else:
                    r_ = 1 - smooth((i - c) / L)
                    cote_a = None; cote_b = warp(fr, 1 + (p - 1) * r_, qx * r_, qy * r_)
            else:                                        # B ≈ warp(A, p, q) : la caméra avance sur A jusqu'au cadrage de B
                if i < c:
                    r_ = smooth((i - debut) / L)
                    cote_a = warp(fr, 1 + (p - 1) * r_, qx * r_, qy * r_)
                    if h: cote_b = k['B']
                else:
                    cote_a = None; cote_b = fr
            if h and c - 2 * h <= i < c:
                u = (i - (c - 2 * h) + 0.5) / (2 * h); w = smooth(u)
                out = cote_a.astype(np.float32) * (1 - w) + cote_b.astype(np.float32) * w
                out *= 1 - PASSAGE[k['mode']][1] * math.sin(math.pi * u)
                buf = np.clip(out + 0.5, 0, 255).astype(np.uint8).tobytes()
            else:
                buf = np.ascontiguousarray(cote_a if i < c else cote_b).tobytes()
            break
        enc.stdin.write(buf); i += 1
    enc.stdin.close(); enc.wait(); dec.wait()
    print(f'→ {dst} ({i} images, {len(coupes)} coupes raccordées)')
    sys.exit(enc.returncode)


if __name__ == '__main__':
    main()
