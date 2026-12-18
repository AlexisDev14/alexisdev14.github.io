#!/usr/bin/python3
# Format « 3 faits » (FORMAT-3-FAITS.md) : plans de RELANCE et de FIN, avec des transitions fluides (demande d'Alexis, 17/12/2026).
#   /usr/bin/python3 -I transition3.py <travail> <N> --mode relance|fin [--actif K] --depuis P [--duree D]
# Déroulé (miroir de l'intro, intro3.py) :
#   0 → 0,45 s : la dernière image du plan P (fin de l'anecdote d'avant) se RÉTRACTE dans sa case du triptyque (fait K−1 ; fin : 3),
#                les autres cases apparaissent autour ;
#   puis cette case passe en fondu à son teaser, s'assombrit et reçoit sa coche dorée (pop) ;
#   pendant la réplique, toutes les cases sont légèrement assombries (le titre, ajouté par soustitres.py --questions, est au centre) ;
#   relance : la case K se rallume puis S'AGRANDIT jusqu'au plein écran (son teaser entier) ; coupe franche vers l'anecdote K.
#   fin : les 3 cases cochées, rallumées à la fin.
# --duree D : durée du plan (la voix voix/pN.mp3 est complétée de silence ; durees.json mis à jour).
# --voix non (fin, avec --duree) : pas de réplique ni de titre (demande d'Alexis, 18/12/2026) : le triptyque coché se rallume
#   aussitôt la coche posée et reste à l'écran ; assembler.sh le fond ensuite dans la conclusion (FONDU_CONCLUSION).
# Écrit out/pN/pN.mp4 (muet) et pN_final.mp4 (voix + bruitages), puis verifier.sh.
import json, math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
from enseignes import Titre, coller as coller_np
from intro3 import TITRE_Y, premiere, bords, reflet, eclat, ICI, W_, H_, FPS, BH, CY, YS, FOND, OR, ease_out_back, smooth, lire, indice, badges

RETRACT, ZOOM = 0.45, 0.5
SOMBRE, TITRE = 0.42, 0.62          # case finie ; toutes les cases pendant le titre


def coche():
    im = Image.new('RGBA', (150, 150), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((5, 5, 145, 145), fill=OR + (255,), outline=(255, 255, 255, 255), width=6)
    d.line([(40, 78), (66, 104), (112, 50)], fill=(19, 51, 93, 255), width=16, joint='curve')
    return im


def main():
    a = sys.argv[1:]
    W, N = os.path.abspath(a[0]), int(a[1])
    opt = dict(zip(a[2::2], a[3::2]))
    mode, K, P = opt.get('--mode', 'relance'), int(opt.get('--actif', 3)), int(opt['--depuis'])
    fini = K - 1 if mode == 'relance' else 3                  # case qui reçoit l'anecdote qui s'achève
    vx = os.path.join(W, 'voix', f'p{N}.mp3')
    sans_voix = opt.get('--voix') == 'non'
    if sans_voix:
        vx = None; D = float(opt['--duree'])
        dj = json.load(open(os.path.join(W, 'durees.json')))
        dj['images'][N - 1] = math.ceil(D * FPS - 1e-6); dj['durees'][N - 1] = round(dj['images'][N - 1] / FPS, 4)
        dj['debuts'] = [round(sum(dj['durees'][:i]), 3) for i in range(len(dj['durees']))]; dj['total'] = round(sum(dj['durees']), 3)
        json.dump(dj, open(os.path.join(W, 'durees.json'), 'w'), indent=1)
    elif '--duree' in opt:
        D = float(opt['--duree']); org = os.path.join(W, 'avant_transitions'); os.makedirs(org, exist_ok=True)
        if not os.path.exists(os.path.join(org, f'p{N}.mp3')):
            subprocess.run(['cp', vx, os.path.join(org, f'p{N}.mp3')], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(org, f'p{N}.mp3'), '-af', f'apad=whole_dur={D},atrim=0:{D}',
                        '-b:a', '192k', vx], check=True)
        dj = json.load(open(os.path.join(W, 'durees.json')))
        dj['images'][N - 1] = math.ceil(D * FPS - 1e-6); dj['durees'][N - 1] = round(dj['images'][N - 1] / FPS, 4)
        dj['debuts'] = [round(sum(dj['durees'][:i]), 3) for i in range(len(dj['durees']))]; dj['total'] = round(sum(dj['durees']), 3)
        json.dump(dj, open(os.path.join(W, 'durees.json'), 'w'), indent=1)
    pdir = os.path.join(W, f'p{N}'); os.makedirs(pdir, exist_ok=True)
    images = math.ceil(D * FPS - 1e-6) if sans_voix else int(subprocess.run(
        ['python3', '-I', os.path.join(ICI, 'duree.py'), W, pdir, f'p{N}'], capture_output=True, text=True, check=True).stdout.strip())
    D = images / FPS
    # sources : dernière image du plan P (plein cadre), teasers en bandes, teaser K en plein cadre (agrandissement)
    der = lire(os.path.join(W, 'out', f'p{P}', f'p{P}.mp4'), None)[-1].astype(np.float32)
    bandes = [lire(os.path.join(W, 'out', f'p{k}', f'p{k}.mp4'), (CY, BH)) for k in (1, 2, 3)]
    pleinK = lire(os.path.join(W, 'out', f'p{K}', f'p{K}.mp4'), None) if mode == 'relance' else None
    suite = premiere(os.path.join(W, 'out', f'p{N + 1}', f'p{N + 1}.mp4')) if mode == 'relance' else None   # coupe invisible vers N+1
    bad, ch = badges(), coche()
    # fin : le titre de chaque partie (intro.json, comme à l'intro) revient sur sa case avec sa coche, calé à gauche de la coche
    cfg = json.load(open(os.path.join(W, 'intro.json'), encoding='utf-8')) if os.path.exists(os.path.join(W, 'intro.json')) else {}
    titres = [Titre(txt, st) for txt, st in cfg.get('titres', [])] if mode == 'fin' else []
    t_zoom = D - ZOOM - 0.02
    t_coche = RETRACT + 0.12
    odir = os.path.join(W, 'out', f'p{N}'); os.makedirs(odir, exist_ok=True)
    muet = os.path.join(odir, f'p{N}.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1920', '-r', '30', '-i', '-',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', muet],
                           stdin=subprocess.PIPE)
    deb = [1.2, 1.0, 2.2]                                     # instant des teasers joués dans les cases (après leur geste clé)
    for f in range(images):
        t = f / FPS
        img = np.empty((H_, W_, 3), np.float32); img[:] = FOND
        r = smooth(t / RETRACT)                                # 0 → 1 : rétractation
        z = smooth((t - t_zoom) / ZOOM) if mode == 'relance' else 0.0
        titre = 0.0 if sans_voix else smooth((t - 0.3) / 0.25) * (1 - smooth((t - (t_zoom - 0.2 if mode == 'relance' else D - 0.45)) / 0.25))
        decal = z * (H_ - BH + 40)                             # les cases s'écartent pendant l'agrandissement
        for k in range(3):
            n = k + 1
            ts = deb[k] + t
            if n == fini: lum = 1 - (1 - SOMBRE) * smooth((t - t_coche) / 0.25)
            elif n < K or mode == 'fin': lum = SOMBRE
            else: lum = 1.0 if n == K else SOMBRE
            if mode == 'fin': lum = lum + (1 - lum) * (smooth((t - (t_coche + 0.45)) / 0.4) if sans_voix else smooth((t - (D - 0.45)) / 0.3))
            lum = min(lum, 1 - (1 - TITRE) * titre) if not (n == fini and t < RETRACT) else lum
            entre = 0.1 + 0.09 * [j for j in (1, 2, 3) if j != fini].index(n) if n != fini else 0   # glissement des autres cases
            dx = 0
            if n != fini:
                if t < entre: continue
                dx = int(round((1 if k % 2 == 0 else -1) * (1 - ease_out_back((t - entre) / 0.36, 1.3)) * W_))
            if n == K and mode == 'relance' and z > 0:         # agrandissement de la case K jusqu'au plein écran
                lum = lum + (1 - lum) * smooth((t - t_zoom) / 0.2)
                h = int(round(BH + z * (H_ - BH))); ys = int(round(CY * (1 - z))); yd = int(round(YS[k] * (1 - z)))
                v = smooth((t - t_zoom) / (ZOOM * 0.6))
                img[yd:yd + h] = (pleinK[indice(len(pleinK), ts)][ys:ys + h] * (1 - v) + suite[ys:ys + h] * v) * lum
                bords(img, yd, h, math.sin(math.pi * z))
                continue
            if n == fini and t < RETRACT:
                continue                                       # dessinée plus bas (fenêtre qui se rétracte)
            y = YS[k]
            if mode == 'relance' and z > 0:
                y = int(round(YS[k] * (1 - z) + (- BH - 40 if n < K else H_ + 40) * z)) if n != K else y
            if y + BH <= 0 or y >= H_: continue
            src = bandes[k][indice(len(bandes[k]), ts)].astype(np.float32)
            if n == fini and t < RETRACT + 0.25:                # fondu fin d'anecdote → teaser
                fin_b = der[CY:CY + BH]; u = smooth((t - RETRACT) / 0.25); src = fin_b * (1 - u) + src * u
            y0, y1 = max(0, y), min(H_, y + BH)
            x0, x1 = max(0, dx), min(W_, W_ + dx)
            if x1 > x0: img[y0:y1, x0:x1] = src[y0 - y:y1 - y, x0 - dx:x1 - dx] * lum
            if mode == 'relance' and n == K and t_zoom - 0.5 <= t < t_zoom + 0.05: reflet(img, y, (t - t_zoom + 0.5) / 0.55)
        if r < 1:                                              # la fin de l'anecdote se rétracte dans la case « fini »
            k = fini - 1
            h = int(round(H_ + r * (BH - H_))); ys = int(round(r * CY)); yd = int(round(r * YS[k]))
            img[yd:yd + h] = der[ys:ys + h]
            bords(img, yd, h, math.sin(math.pi * min(1.0, r * 1.15)) if r > 0 else 0)
        for yy in (640, 1280):
            if mode == 'relance' and z > 0: continue
            img[yy:yy + 3] = img[yy:yy + 3] * (1 - r) + np.array(OR, np.float32) * r
        for k, tt in enumerate(titres):
            t0 = t_coche if k + 1 == fini else 0.45                # avec sa coche
            if t < t0: continue
            spr = tt.image(t - t0)
            coller_np(img, spr, 918 - tt.larg / 2, YS[k] + TITRE_Y[tt.style] + tt.dy, 1.0, 1.0, (YS[k], YS[k] + BH))
        out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')
        for k in range(3):
            n = k + 1
            if mode == 'relance' and z > 0:
                if n == K or z > 0.3: continue
            y = YS[k]
            s = ease_out_back((t - (0.3 if n == fini else 0.42)) / 0.25, 2.0)
            if s > 0.02:
                b = bad[k].resize((max(2, int(112 * s)), max(2, int(112 * s))), Image.LANCZOS)
                out.alpha_composite(b, (int(80 - b.width / 2), int(y + 76 - b.height / 2)))
            fait = n < K if mode == 'relance' else True
            if fait:
                if n == fini:                                  # coup de tampon : tombe de 2× en 0,14 s, onde et étincelles à l'impact
                    q = (t - t_coche) / 0.14
                    c = 0 if q < 0 else (2.0 - 1.0 * (q ** 2) if q < 1 else 1 + 0.08 * math.exp(-8 * (q - 1) * 0.14) * math.cos(30 * (q - 1) * 0.14))
                    al = min(1.0, max(0.0, q * 1.5))
                else:
                    c = ease_out_back((t - 0.45) / 0.25, 2.0); al = 1.0
                if c > 0.02 and al > 0.02:
                    cc = ch.resize((max(2, int(124 * c)), max(2, int(124 * c))), Image.LANCZOS)
                    if al < 1: cc.putalpha(cc.getchannel('A').point(lambda p: int(p * al)))
                    out.alpha_composite(cc, (int(992 - cc.width / 2), int(y + 84 - cc.height / 2)))   # en haut à droite : jamais sous le titre central
                if n == fini: eclat(out, 992, y + 84, (t - t_coche - 0.14) / 0.5)
        enc.stdin.write(out.convert('RGB').tobytes())
    enc.stdin.close(); enc.wait()
    sons = ("m.glisse(0.0, %.2f, 0.0, 0.0, db=-31)\nm.objet_pose(%.2f, 0.4, db=-31)\nm.carillon(%.2f, db=-33, pan=0.4)\n" % (RETRACT, t_coche + 0.14, t_coche + 0.16)
            + ("m.glisse(%.2f, %.2f, 0.0, 0.0, db=-31)\n" % (t_zoom, t_zoom + ZOOM) if mode == 'relance' else ""))
    subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import Mix\nm = Mix(seed=%d)\n" % N
                    + sons + "m.write('sfx.wav')\n", ICI], cwd=pdir, check=True)
    final = os.path.join(odir, f'p{N}_final.mp4')
    subprocess.run(['/usr/bin/python3', '-c', "import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import mux; mux(*sys.argv[2:])", ICI,
                    muet, os.path.join(pdir, 'sfx.wav'), final] + ([vx] if vx else []), cwd=pdir, check=True)
    subprocess.run([os.path.join(ICI, 'planche.sh'), final, os.path.join(odir, 'planche.png')], capture_output=True)
    sys.exit(subprocess.run([os.path.join(ICI, 'verifier.sh'), final], cwd=pdir).returncode)


if __name__ == '__main__':
    main()
