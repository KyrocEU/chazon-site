"""Prepare the Reel + cover node for an actual local file. Requires ffprobe."""
import argparse
import json
import subprocess
from pathlib import Path
from reel_geometry import displayed_ratio

def measured(path):
    data = subprocess.check_output(['ffprobe', '-v','error','-select_streams','v:0','-show_streams','-of','json',str(path.resolve(strict=True))])
    streams = json.loads(data)['streams']
    if not streams:
        raise ValueError('No video stream')
    return displayed_ratio(streams[0])[0]

def assemble(key, video, cover, title, caption, approved):
    ratio = measured(video)
    if min(len(title.strip()), len(caption.strip()), len(key.strip()))==0 or cover.stat().st_size==0:
        raise ValueError('Each draft needs an ID, title, caption and cover.')
    measured(cover)
    return dict(id=key, video=video.name, cover=cover.name, title=title, caption=caption,
                approved=approved, ratio=f'{ratio.numerator}:{ratio.denominator}')

if __name__ == '__main__':
    cmd=argparse.ArgumentParser(description=__doc__)
    for field in ('video','cover','caption'):
        cmd.add_argument(field,type=Path)
    for field in ('id','title'):
        cmd.add_argument('--'+field,required=True)
    cmd.add_argument('--approved',action='store_true')
    args=cmd.parse_args()
    row=assemble(args.id,args.video,args.cover,args.title,args.caption.read_text(encoding='utf-8').strip(),args.approved)
    print('return [{json: '+json.dumps(row,ensure_ascii=False)+'}];')
