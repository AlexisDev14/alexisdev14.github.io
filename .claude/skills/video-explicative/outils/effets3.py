#!/usr/bin/python3
"""Format « 3 faits » : effets de RÉVÉLATION, posés au montage (20/12/2026). Les plans sont rendus en cadrage constant ; ici, sur
chaque révélation, la caméra s'approche doucement du sujet, un projecteur se resserre sur lui, le reste de la scène s'assombrit et
un coup sourd marque l'instant ; tout revient avant la coupe : le recul face au rideau est donc identique d'un plan à l'autre.

  /usr/bin/python3 -I effets3.py <travail> <entrée.mp4> <sortie.mp4> [effets.json]     (après fondus3.py, avant soustitres.py)

effets.json : liste de {"plan": N, "t": s dans le plan (le mot clé), "x": px, "y": px (sujet, 1080 × 1920)} et, en option,
  "z" zoom (1.25), "entree" s d'approche avant t (0.45), "tenue" s après t (0.7), "sortie" s de retour (0.6),
  "sombre" assombrissement hors du projecteur (0.5 ; 0 = pas de projecteur), "r" rayon du projecteur (380), "son" (true).
Une approche qui déborderait du plan est raccourcie pour finir avant sa coupe.
"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ICI)
from fondus3 import borne, nb_images, warp
W_, H_, FPS, SR = 1080, 1920, 30, 48000


def doux(u):
    u = min(max(u, 0.0), 1.0); return u * u * u * (u * (6 * u - 15) + 10)


def sourd():
    """Coup sourd de théâtre : grosse caisse feutrée et long souffle grave."""
    t = np.arange(int(1.1 * SR)) / SR
    f = 44 + 46 * np.exp(-t / 0.05)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.28) + 0.35 * np.sin(2 * np.pi * 2 * np.cumsum(f) / SR) * np.exp(-t / 0.12)
    return s * np.minimum(1, t / 0.004) / 1.2


def main():
    W, src, dst = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
    eff = json.load(open(sys.argv[4] if len(sys.argv) > 4 else os.path.join(W, 'effets.json')))
    n_plans = len(json.load(open(os.path.join(W, 'durees.json')))['images'])
    debut, cumul = {}, 0
    for n in range(1, n_plans + 1):
        debut[n] = cumul; cumul += nb_images(os.path.join(W, 'out', f'p{n}', f'p{n}_final.mp4'))
    debut[n_plans + 1] = cumul
    yy, xx = np.mgrid[0:H_, 0:W_].astype(np.float32); liste = []
    for e in eff:
        n = e['plan']; c = debut[n] / FPS + e['t']; ent, ten, sor = e.get('entree', .45), e.get('tenue', .7), e.get('sortie', .6)
        d0, d1 = max(debut[n] / FPS, c - ent), min(debut[n + 1] / FPS - 0.05, c + ten + sor)
        sor = min(sor, (d1 - c) * 0.6); a = d1 - sor
        z = e.get('z', 1.25); dx, dy = borne(z, (W_ / 2 - e['x']) * z, (H_ * 0.46 - e['y']) * z)
        px, py = W_ / 2 + (e['x'] - W_ / 2) * z + dx, H_ / 2 + (e['y'] - H_ / 2) * z + dy; r = e.get('r', 380)
        m = np.sqrt(((xx - px) / r) ** 2 + ((yy - py) / (r * 1.25)) ** 2)
        m = np.clip((1.35 - m) / 0.6, 0, 1); m = m * m * (3 - 2 * m)
        liste.append(dict(d0=d0, c=c, a=a, d1=d1, z=z, dx=dx, dy=dy, m=m[..., None], s=e.get('sombre', .5), son=e.get('son', True)))
        print(f'p{n} : approche ×{z:.2f} de {d0:.2f} à {d1:.2f} s (instant fort {c:.2f} s)')
    total = nb_images(src); piste = np.zeros(int((total / FPS + 1) * SR), np.float32); s = sourd()
    for e in liste:
        if e['son']:
            i = int(e['c'] * SR); piste[i:i + len(s)] += (s[:len(piste) - i] * 10 ** (-13 / 20)).astype(np.float32)
    wav = dst + '.sourd.wav'
    with wave.open(wav, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(piste, -1, 1) * 32767).astype('<i2').tobytes())
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W_}x{H_}', '-r', '30', '-i', '-',
                            '-i', src, '-i', wav, '-filter_complex',
                            '[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0[b];[1:a][b]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.84:level=false,aresample=48000[a]',
                            '-map', '0:v', '-map', '[a]', '-c:a', 'aac', '-b:a', '192k', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
    taille = W_ * H_ * 3; i = 0
    while True:
        buf = dec.stdout.read(taille)
        if len(buf) < taille: break
        t = i / FPS
        for e in liste:
            if not e['d0'] < t < e['d1']: continue
            k = doux((t - e['d0']) / max(0.01, e['c'] - e['d0'])) * (1 - doux((t - e['a']) / (e['d1'] - e['a'])))
            if k < 1e-3: break
            fr = warp(np.frombuffer(buf, np.uint8).reshape(H_, W_, 3), 1 + (e['z'] - 1) * k, e['dx'] * k, e['dy'] * k)
            if e['s'] > 0: fr = np.clip(fr * (1 - k * (e['s'] * (1 - e['m']) - 0.05 * e['m'])) + 0.5, 0, 255).astype(np.uint8)
            buf = np.ascontiguousarray(fr).tobytes(); break
        enc.stdin.write(buf); i += 1
    enc.stdin.close(); enc.wait(); dec.wait(); os.remove(wav)
    print(f'→ {dst} ({i} images, {len(liste)} révélations)'); sys.exit(enc.returncode)


if __name__ == '__main__':
    main()
