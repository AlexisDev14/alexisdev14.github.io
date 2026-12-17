#!/usr/bin/env python3
# Format « 3 faits » (FORMAT-3-FAITS.md) : plan de montage « triptyque » — les 3 teasers animés empilés (fait 1 en haut,
# 2 au milieu, 3 en bas), pour « Bouge pas, on y répond », les relances et la fin. Aucun rendu de marionnettes : les bandes
# sont recadrées dans les rendus muets des teasers (out/p1/p1.mp4, p2, p3).
#
#   python3 -I triptyque.py <travail> <N> --mode bp|relance|fin [--actif K] [--teasers 1,2,3] [--fondu P]
#     bp      : les 3 cases allumées ; --fondu P = les 0,3 premières secondes en fondu depuis la dernière image du plan P
#     relance : case K allumée (cadre doré), cases < K éteintes et cochées, cases > K éteintes
#     fin     : les 3 cases cochées, allumées
# Durée = celle du plan N dans <travail>/durees.json (voix/pN.mp3 déjà complétée par voix3.py). Écrit, comme produire.sh :
#   <travail>/pN/duree.json, sfx.wav ; <travail>/out/pN/pN.mp4 (muet, même encodage que render.cjs) et pN_final.mp4 (voix +
#   bruitages), puis verifier.sh.
# Bande : 1080 × 626, prise à y 827–1453 de chaque teaser (consigne des ateliers : l'action du teaser y est lisible) ;
# chaque teaser est joué en aller-retour (pas de saut à la boucle).
import os, subprocess, sys, tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
BAND_H, CROP_Y = 626, 827
YS = [7, 647, 1287]                     # haut de chaque bande (marges et filets de 14 px)
FOND, OR, NUIT = (3, 10, 22), (201, 164, 68), (19, 51, 93)


def run(cmd):
    subprocess.run(cmd, check=True)


def badges(tmp):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(os.path.join(ICI, 'polices', 'InterDisplay-Black.otf'), 64)
    out = {}
    for k in (1, 2, 3):
        im = Image.new('RGBA', (112, 112), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.ellipse((4, 4, 108, 108), fill=NUIT + (255,), outline=OR + (255,), width=6)
        w = d.textlength(str(k), font=f); d.text(((112 - w) / 2, 14), str(k), font=f, fill=(255, 255, 255, 255))
        out[f'n{k}'] = os.path.join(tmp, f'n{k}.png'); im.save(out[f'n{k}'])
    im = Image.new('RGBA', (150, 150), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((5, 5, 145, 145), fill=OR + (255,), outline=(255, 255, 255, 255), width=6)
    d.line([(40, 78), (66, 104), (112, 50)], fill=NUIT + (255,), width=16, joint='curve')
    out['coche'] = os.path.join(tmp, 'coche.png'); im.save(out['coche'])
    im = Image.new('RGBA', (1080, BAND_H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((3, 3, 1076, BAND_H - 4), outline=OR + (255,), width=8)
    out['cadre'] = os.path.join(tmp, 'cadre.png'); im.save(out['cadre'])
    return out


def main():
    a = sys.argv[1:]
    travail, n = os.path.abspath(a[0]), int(a[1])
    opt = dict(zip(a[2::2], a[3::2]))
    mode, actif = opt.get('--mode', 'bp'), int(opt.get('--actif', 0))
    teasers = [int(x) for x in opt.get('--teasers', '1,2,3').split(',')]
    pdir, odir = os.path.join(travail, f'p{n}'), os.path.join(travail, 'out', f'p{n}')
    os.makedirs(pdir, exist_ok=True); os.makedirs(odir, exist_ok=True)
    images = int(subprocess.run(['python3', '-I', os.path.join(ICI, 'duree.py'), travail, pdir, f'p{n}'],
                                capture_output=True, text=True, check=True).stdout.strip())
    D = images / 30
    tmp = tempfile.mkdtemp()
    b = badges(tmp)
    ins, fc = [], []
    for i, t in enumerate(teasers):
        src = os.path.join(travail, 'out', f'p{t}', f'p{t}.mp4')
        if not os.path.exists(src): sys.exit(f'teaser manquant : {src}')
        ins += ['-i', src]
        sombre = (mode == 'relance' and i + 1 != actif)
        fc.append(f'[{i}:v]crop=1080:{BAND_H}:0:{CROP_Y},split[f{i}][r{i}];[r{i}]reverse[b{i}];[f{i}][b{i}]concat=n=2:v=1,'
                  f'loop=loop=-1:size=400,trim=duration={D:.4f},setpts=PTS-STARTPTS'
                  + (',colorchannelmixer=rr=0.38:gg=0.38:bb=0.42' if sombre else '') + f'[v{i}]')
    k = len(teasers)
    ins += ['-f', 'lavfi', '-i', f'color=c=0x030A16:s=1080x1920:r=30:d={D:.4f}']
    fond = k
    for key in ('n1', 'n2', 'n3', 'coche', 'cadre'):
        ins += ['-loop', '1', '-t', f'{D:.4f}', '-i', b[key]]
    idx = {key: k + 1 + j for j, key in enumerate(('n1', 'n2', 'n3', 'coche', 'cadre'))}
    cur = f'[{fond}:v]'
    # filets dorés entre les bandes
    fc.append(f'{cur}drawbox=x=0:y=640:w=1080:h=3:color=0xC9A444@1:t=fill,drawbox=x=0:y=1280:w=1080:h=3:color=0xC9A444@1:t=fill[bg]')
    cur = '[bg]'
    for i in range(k):
        y = YS[i]
        fc.append(f'{cur}[v{i}]overlay=0:{y}:shortest=1[o{i}]'); cur = f'[o{i}]'
        fc.append(f'[{idx["n" + str(i + 1)]}:v]copy[nb{i}]')
        fc.append(f'{cur}[nb{i}]overlay=24:{y + 20}[on{i}]'); cur = f'[on{i}]'
        coche = (mode == 'fin') or (mode == 'relance' and i + 1 < actif)
        if coche:
            fc.append(f'[{idx["coche"]}:v]copy[c{i}]')
            fc.append(f'{cur}[c{i}]overlay=900:{y + BAND_H // 2 - 75}[oc{i}]'); cur = f'[oc{i}]'
        if mode == 'relance' and i + 1 == actif:
            fc.append(f'[{idx["cadre"]}:v]copy[cd{i}]')
            fc.append(f'{cur}[cd{i}]overlay=0:{y}[ocd{i}]'); cur = f'[ocd{i}]'
    fc.append(f'{cur}fps=30,format=yuv420p,trim=end_frame={images}[out]')
    muet = os.path.join(odir, f'p{n}.mp4')
    brut = os.path.join(tmp, 'brut.mp4') if '--fondu' in opt else muet
    run(['ffmpeg', '-y', '-loglevel', 'error'] + ins + ['-filter_complex', ';'.join(fc), '-map', '[out]', '-frames:v', str(images),
         '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', brut])
    if '--fondu' in opt:
        p = int(opt['--fondu'])
        der = os.path.join(tmp, 'der.png')
        run(['ffmpeg', '-y', '-loglevel', 'error', '-sseof', '-0.1', '-i', os.path.join(travail, 'out', f'p{p}', f'p{p}.mp4'),
             '-update', '1', '-frames:v', '1', der])
        run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-t', f'{D:.4f}', '-framerate', '30', '-i', der, '-i', brut,
             '-filter_complex', '[0:v]format=rgba,fade=t=out:st=0:d=0.3:alpha=1[a];[1:v][a]overlay=0:0:shortest=1,format=yuv420p,'
             f'trim=end_frame={images}[out]', '-map', '[out]', '-frames:v', str(images),
             '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', muet])
    # bruitages : un souffle d'apparition à l'entrée, une pose à chaque coche nouvelle
    script = ("import sys; sys.path.insert(0, sys.argv[1]); from sfx_lib import Mix\n"
              "m = Mix(seed=7)\nm.glisse(0.0, 0.25, -0.3, 0.3, db=-34)\n"
              + ("m.objet_pose(0.35, 0.2, db=-30)\n" if mode in ('relance', 'fin') else "")
              + "m.write(sys.argv[2])\n")
    subprocess.run(['/usr/bin/python3', '-c', script, ICI, 'sfx.wav'], cwd=pdir, check=True)
    final = os.path.join(odir, f'p{n}_final.mp4')
    subprocess.run(['/usr/bin/python3', '-I', '-c',
                    f"import sys; sys.path.insert(0, '{ICI}'); from sfx_lib import mux; "
                    f"mux('{muet}', '{os.path.join(pdir, 'sfx.wav')}', '{final}', '{os.path.join(travail, 'voix', f'p{n}.mp3')}')"],
                   cwd=pdir, check=True)
    run([os.path.join(ICI, 'planche.sh'), final, os.path.join(odir, 'planche.png')])
    sys.exit(subprocess.run([os.path.join(ICI, 'verifier.sh'), final]).returncode)


if __name__ == '__main__':
    main()
