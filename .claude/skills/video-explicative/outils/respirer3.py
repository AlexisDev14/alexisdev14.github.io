#!/usr/bin/python3
"""Format « 3 faits » : RESPIRATIONS entre les phrases d'une anecdote (demande d'Alexis, 17/12/2026 : rythme trop pressé).

  /usr/bin/python3 -I respirer3.py <travail> [plan.json]

Pour chaque coupe pN → pN+1 du plan (défaut <travail>/fondus.json, le même que fondus3.py), prolonge pN_final.mp4 d'une courte
pause : dernière image tenue, silence. C'est pendant cette pause que fondus3.py fait son fondu et son recadrage (la scène suivante
démarre donc pile à son début, voix comprise). Durées : fondu 0,4 s, lieu 0,6 s, net 0,2 s.
Idempotent : les originaux sont gardés dans <travail>/avant_respiration/ et la pause est toujours refaite à partir d'eux.
Met à jour durees.json et <travail>/pN/duree.json (verifier.sh).
"""
import json, os, shutil, subprocess, sys

ICI = os.path.dirname(os.path.abspath(__file__))
PAUSE = {'fondu': 12, 'lieu': 18, 'noir': 18, 'net': 6}   # images (30 im/s)


def main():
    W = os.path.abspath(sys.argv[1])
    plan = json.load(open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(W, 'fondus.json')))
    org = os.path.join(W, 'avant_respiration'); os.makedirs(org, exist_ok=True)
    dj = json.load(open(os.path.join(W, 'durees.json')))
    for k, mode in sorted(plan.items(), key=lambda kv: int(kv[0])):
        n = int(k); f = os.path.join(W, 'out', f'p{n}', f'p{n}_final.mp4'); src = os.path.join(org, f'p{n}_final.mp4')
        if not os.path.exists(src): shutil.copy(f, src)
        img0 = int(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries',
                                   'stream=nb_read_frames', '-of', 'csv=p=0', src], capture_output=True, text=True, check=True).stdout)
        p = PAUSE[mode]; tot = img0 + p; d = tot / 30
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf', f'tpad=stop_mode=clone:stop={p}', '-af', f'apad=whole_dur={d:.4f},atrim=0:{d:.4f}',
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-r', '30',
                        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', f], check=True)
        dj['images'][n - 1] = tot; dj['durees'][n - 1] = round(d, 4)
        print(f'p{n} : +{p / 30:.2f} s ({mode})')
    dj['debuts'] = [round(sum(dj['durees'][:i]), 3) for i in range(len(dj['durees']))]; dj['total'] = round(sum(dj['durees']), 3)
    json.dump(dj, open(os.path.join(W, 'durees.json'), 'w'), indent=1)
    for k in plan:                                                   # duree.json de chaque plan, lu par verifier.sh
        pd = os.path.join(W, f'p{k}'); os.makedirs(pd, exist_ok=True)
        subprocess.run(['python3', '-I', os.path.join(ICI, 'duree.py'), W, pd, f'p{k}'], capture_output=True, check=True)
    print(f'durée des plans : {dj["total"]:.2f} s')


if __name__ == '__main__':
    main()
