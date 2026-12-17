#!/usr/bin/env python3
"""Adoucit les coupes internes des anecdotes (format « 3 faits ») sans toucher au son ni aux durées.

  /usr/bin/python3 -I fondus3.py <travail> <entrée.mp4> <sortie.mp4> [plan.json]

plan.json (défaut <travail>/fondus.json) : {"5": "fondu", "8": "net", "10": "noir", …} — la clé N désigne la coupe pN → pN+1.
  - fondu : fondu enchaîné de 0,47 s centré sur la coupe (même lieu : la scène « glisse » d'un état à l'autre, plus de saut) ;
  - noir  : la lumière de la scène baisse puis remonte sur le nouveau décor (changement de lieu, façon jeu d'orgue) ;
  - net   : coupe franche, gardée volontairement (rythme) ; toute coupe absente du plan reste franche.
Seule la zone de la scène (là où les deux images diffèrent, fondue sur les bords) est traitée : cadre, rideaux et avant-scène,
identiques d'un plan à l'autre, ne bougent pas. Les images de part et d'autre de la coupe sont figées pour le mélange (la voix
garde exactement son calage). Lit les plans dans <travail>/out/pN/pN_final.mp4 pour situer les coupes.
"""
import json, os, subprocess, sys
import numpy as np

W_, H_ = 1080, 1920
DEMI = {'fondu': 7, 'noir': 6}       # images de chaque côté de la coupe


def smooth(u):
    u = np.clip(u, 0.0, 1.0); return u * u * (3 - 2 * u)


def nb_images(f):
    r = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames',
                        '-of', 'csv=p=0', f], capture_output=True, text=True, check=True)
    return int(r.stdout.strip())


def image(f, derniere=False):
    a = (['-sseof', '-0.2'] if derniere else []) + ['-i', f]
    r = subprocess.run(['ffmpeg', '-v', 'error'] + a + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
    fr = np.frombuffer(r.stdout, np.uint8).reshape(-1, H_, W_, 3)
    return (fr[-1] if derniere else fr[0]).astype(np.float32)


def masque_scene(a, b):
    """Zone de la scène : rectangle englobant les différences entre les deux images, bords fondus (40 px)."""
    d = np.abs(a - b).max(axis=2) > 18
    ys, xs = np.where(d)
    if len(ys) < 500: return np.ones((H_, W_, 1), np.float32)
    y0, y1 = np.percentile(ys, [0.5, 99.5]).astype(int); x0, x1 = np.percentile(xs, [0.5, 99.5]).astype(int)
    yy = np.arange(H_, dtype=np.float32)[:, None]; xx = np.arange(W_, dtype=np.float32)[None, :]
    f = 40.0
    m = np.clip((yy - y0 + f) / f, 0, 1) * np.clip((y1 + f - yy) / f, 0, 1) * np.clip((xx - x0 + f) / f, 0, 1) * np.clip((x1 + f - xx) / f, 0, 1)
    return m[..., None]


def main():
    W, src, dst = sys.argv[1:4]
    plan = json.load(open(sys.argv[4] if len(sys.argv) > 4 else os.path.join(W, 'fondus.json')))
    n_plans = len(json.load(open(os.path.join(W, 'durees.json')))['images'])
    fins, cumul = {}, 0                                         # fins[N] : indice de la 1re image de pN+1 dans la vidéo
    for n in range(1, n_plans + 1):
        cumul += nb_images(os.path.join(W, 'out', f'p{n}', f'p{n}_final.mp4')); fins[n] = cumul
    # position réelle de chaque coupe dans la vidéo montée (l'assemblage peut la décaler d'une image ou deux) : plus forte
    # différence d'une image à la suivante à ±4 images de la position calculée, sur une copie réduite en gris
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-vf', 'scale=135:240,format=gray', '-f', 'rawvideo', '-'], capture_output=True, check=True)
    g = np.frombuffer(r.stdout, np.uint8).reshape(-1, 240, 135).astype(np.float32)
    saut = np.r_[0, np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))]          # saut[i] : écart entre l'image i-1 et l'image i
    coupes = {}
    for k, mode in plan.items():
        n = int(k)
        if mode not in DEMI: continue
        a = image(os.path.join(W, 'out', f'p{n}', f'p{n}_final.mp4'), derniere=True)
        b = image(os.path.join(W, 'out', f'p{n + 1}', f'p{n + 1}_final.mp4'))
        c = fins[n] - 4 + int(np.argmax(saut[fins[n] - 4:fins[n] + 5]))
        coupes[c] = (mode, a, b, masque_scene(a, b))
        print(f'coupe p{n} → p{n + 1} (image {c}, calculée {fins[n]}) : {mode}')
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W_}x{H_}', '-r', '30', '-i', '-',
                            '-i', src, '-map', '0:v', '-map', '1:a', '-c:a', 'copy', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
    taille = W_ * H_ * 3; i = 0
    while True:
        buf = dec.stdout.read(taille)
        if len(buf) < taille: break
        for c, (mode, a, b, m) in coupes.items():
            h = DEMI[mode]
            if not c - h <= i < c + h: continue
            fr = np.frombuffer(buf, np.uint8).reshape(H_, W_, 3).astype(np.float32)
            u = (i - (c - h) + 0.5) / (2 * h)                  # 0 → 1 sur la fenêtre
            if mode == 'fondu':
                w = smooth(u)
                mix = fr * (1 - w) + b * w if i < c else a * (1 - w) + fr * w
            else:                                               # noir : la scène s'éteint puis se rallume sur le nouveau décor
                w = 1 - 0.88 * smooth(1 - abs(2 * u - 1) * 1.15)
                mix = fr * w
            out = fr * (1 - m) + mix * m
            buf = np.clip(out + 0.5, 0, 255).astype(np.uint8).tobytes()
            break
        enc.stdin.write(buf); i += 1
    enc.stdin.close(); enc.wait(); dec.wait()
    print(f'→ {dst} ({i} images, {len(coupes)} coupes adoucies)')
    sys.exit(enc.returncode)


if __name__ == '__main__':
    main()
