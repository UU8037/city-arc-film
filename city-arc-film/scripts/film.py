"""Run with Python 3.10+, numpy and an FFmpeg with libx264 and libass."""
import argparse, json, os, re, shutil, subprocess as sp, sys, tempfile
from pathlib import Path
from datetime import datetime
sys.dont_write_bytecode=True
CACHE=Path(os.getenv('CODEX_HOME') or Path.home()/'.codex')/'tools'/'city-arc-film'
sys.path.append(str(CACHE))
import numpy as np
from score import compose, PALETTES

TEMPLATE=[0,62,93,124,154,186,201,217,232,248,263,278,294,309,325,341,371,387,395,403,433,449,464,480,494,509,523,529,536,543,549,556,562,569,576,590,720]
def engine():
    cmd=os.getenv('CITY_FFMPEG') or shutil.which('ffmpeg')
    if not cmd:
        import imageio_ffmpeg
        cmd=imageio_ffmpeg.get_ffmpeg_exe()
    return cmd
def ff(*args,raw=False,cwd=None):
    return sp.run([engine(),'-loglevel','error','-nostdin','-y',*map(str,args)],
                  check=True,stdout=sp.PIPE if raw else sp.DEVNULL,cwd=cwd).stdout
def clock(n,fps,ass=False):
    # libass timestamps are centiseconds. Floor so that a cue appears on its first frame.
    rate=100 if ass else 1000
    a,b=divmod(n*rate//fps if ass else round(n*rate/fps),rate)
    h,a=divmod(a,3600)
    m,s=divmod(a,60)
    return f'{h}:{m:02}:{s:02}.{b:02}' if ass else f'{h:02}:{m:02}:{s:02},{b:03}'
def scan(path,mode,limit):
    if mode=='music':
        pcm=ff('-i',path,'-t',limit,'-map','0:a:0','-ac',1,'-ar',12000,'-f','f32le','-',raw=True)
        y=np.frombuffer(pcm,dtype='<f4')
        if len(y)<1200: raise ValueError('Audio too short')
        a=np.lib.stride_tricks.sliding_window_view(y,480)[::120]
        spec=np.log1p(6*np.abs(np.fft.rfft(a*np.hanning(480))))
        flux=np.maximum(0,np.diff(spec,axis=0)).mean(axis=1)
        floor=np.median(flux)
        found=[]
        for i in np.argsort(-flux):
            if flux[i]<max(.005,floor*1.75) or len(found)>=limit*4: break
            if all(abs(i-j)>13 for j in found): found.append(int(i))
        print(json.dumps([round((i+2)*.01,3) for i in sorted(found)]))
    else:
        buf=ff('-i',path,'-t',limit,'-an','-vf','fps=30,scale=96:54,format=gray','-f','rawvideo','-',raw=True)
        a=np.frombuffer(buf,dtype=np.uint8).reshape(-1,96*54).astype('float32')
        if not len(a): raise ValueError('No video')
        values=np.abs(np.diff(a,axis=0)).mean(axis=1)
        print(json.dumps({'duration':round(len(a)/30,3),'cut_candidates':[
            [round((i+1)/30,3),round(float(v),1)] for i,v in enumerate(values) if v>8]}))
def check(d,root,strict):
    shots=d['shots']
    fps=d.get('fps',30)
    if not d['city'].strip() or not shots or not isinstance(fps,int) or not 12<=fps<=60:
        raise ValueError('City, shots and integer FPS 12..60 required')
    if 'cuts' in d: cuts=d['cuts']
    elif all('frames' in s for s in shots):
        cuts=[0]
        for s in shots: cuts.append(cuts[-1]+s['frames'])
    elif len(shots)==36 and fps==30 and not any('frames' in s for s in shots):
        cuts=TEMPLATE
    else: raise ValueError('Provide cuts or frames for every shot')
    if len(cuts)!=len(shots)+1 or cuts[0]!=0 or not all(isinstance(t,int) for t in cuts) or any(x>=y for x,y in zip(cuts,cuts[1:])):
        raise ValueError('Bad cuts: need N+1 strictly increasing integer frame indices from 0')
    if 'duration' in d and round(d['duration']*fps)!=cuts[-1]:
        raise ValueError('Duration mismatch')
    music=d['music']
    if music.get('start',0)<0: raise ValueError('Negative music start')
    if 'file' in music:
        if strict and not (root/music['file']).is_file(): raise FileNotFoundError(music['file'])
    elif music.get('palette') not in PALETTES: raise ValueError('Choose a palette or music file')
    for i,s in enumerate(shots,1):
        if not s.get('name') or not s.get('src'): raise ValueError(f'Missing src/name at {i}')
        if strict and not (root/s['src']).is_file(): raise FileNotFoundError(s['src'])
        if 'start' in s or 'end' in s:
            if not 0<=s['start']<s['end']: raise ValueError(f'Bad source interval at {i}')
        if s.get('fx','still') not in ('still','water','steam','glint'): raise ValueError(f'Bad fx at {i}')
        if not 0<s.get('apex',.505)<1 or not 1<=s.get('zoom',1)<=4: raise ValueError(f'Bad framing at {i}')
    for key in ('copy','end'):
        prev=0
        for a,b,t in d.get(key,[]):
            if not prev<=a<b<=cuts[-1] or not all(isinstance(v,int) for v in (a,b)) or not t.strip():
                raise ValueError('Invalid or overlapping captions: '+key)
            prev=b
    if not d.get('end'): d['end']=[[cuts[-2],cuts[-1],d['city']]]
    if d['end'][0][0]<cuts[-2] or (d.get('copy') and d['copy'][-1][1]>d['end'][0][0]):
        raise ValueError('End credits overlap')
    return cuts,fps
def design(d,c,f,out):
    text=['镜号\t入帧\t出帧(不含)\t开始秒\t时长秒\t主题\t文件\t画面\t动作\t来源']
    for i,s in enumerate(d['shots']):
        fields=[f'{i+1:02}',c[i],c[i+1],f'{c[i]/f:.3f}',f'{(c[i+1]-c[i])/f:.3f}',
                s['name'],s['src'],s.get('visual',''),s.get('action',s.get('fx','')),s.get('source','')]
        text.append('\t'.join(str(x).replace('\t',' ').replace('\n',' ') for x in fields))
    (out/'分镜.tsv').write_text('\n'.join(text),encoding='utf-8-sig')
    (out/'timeline.json').write_text(json.dumps(dict(d,cuts=c),ensure_ascii=False,indent=2),encoding='utf8')
    for mode in ('poem','names'):
        cues=d.get('copy',[]) if mode=='poem' else []
        if not cues:
            cues=[[c[i],c[i+1],s.get('label',s['name'])] for i,s in enumerate(d['shots'][:-1]) if s.get('label',s['name']) and (c[i+1]-c[i])/f>=.32]
        cues=cues+d['end']
        srt=[]
        ass=['[Script Info]','ScriptType: v4.00+','PlayResX: 1920','PlayResY: 1080','ScaledBorderAndShadow: yes','[V4+ Styles]',
             'Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding']
        for style,font,size,color in [('Light','FangSong',60 if mode=='poem' else 45,'00EAF5FF'),('Dark','FangSong',60 if mode=='poem' else 45,'0027231D'),('End','KaiTi',113,'00EAF5FF')]:
            font=d.get('title_font' if style=='End' else 'font',font)
            ass.append(f'Style: {style},{font},{size},&H{color},&H00FFFFFF,&HAA001111,&H99000000,0,0,0,0,100,100,8,0,1,0.45,1,5,0,0,0,1')
        ass+=['[Events]','Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text']
        for k,(a,b,t) in enumerate(cues,1):
            if re.search(r'[{}\\\r\n]',t): raise ValueError('Use plain one-line captions')
            srt.append(f'{k}\n{clock(a,f)} --> {clock(b,f)}\n{t}\n')
            for i,s in enumerate(d['shots']):
                l,r=max(a,c[i]),min(b,c[i+1])
                if r<=l: continue
                light=s.get('bright',False)
                style='End' if i==len(c)-2 else 'Dark' if light else 'Light'
                fx=r'\pos(960,237)'
                if style=='End' and light: fx+=r'\1c&H27231D&'
                if r==c[-1] and r-l>f: fx+=r'\fad(0,350)'
                ass.append(f'Dialogue: 0,{clock(l,f,True)},{clock(r,f,True)},{style},,0,0,0,,{{{fx}}}{t}')
        (out/(mode+'.srt')).write_text('\n'.join(srt),encoding='utf-8-sig')
        (out/(mode+'.ass')).write_text('\n'.join(ass)+'\n',encoding='utf-8-sig')

def effect(buf,fx,t,u):
    """Additive moving illumination over a locked plate. No camera or contour warping."""
    if fx=='still': return buf
    im=np.frombuffer(buf,np.uint8).reshape(1080,1920,3).copy()
    if fx=='steam':
        a=im[158:543,635:1285]
        y,x=np.ogrid[:385,:650]
        h=(385-y.astype('f'))/385
        x=x.astype('f')
        v=np.zeros(a.shape[:2],np.float32)
        for j in range(4):
            center=160+68*j+88*h+35*np.sin(7*h-3*t+j)+h*32*np.cos(12*h-5*t+j*.7)
            v+=12*np.exp(-((x-center)/(9+42*h))**2)*np.sin(np.pi*h)*(.65+.35*np.cos(11*h-6*t+j))
        amount=v
    elif fx=='water':
        a=im[648:1080]
        y,x=np.ogrid[:432,:1920]
        y=y.astype('f')
        x=x.astype('f')
        # Specular reflection of the bank lights, restricted to water.
        slope=np.sin(y*.52-3*t+.012*x+np.sin(.034*x+.08*y+t))+.55*np.cos(.73*y+.031*x+2*t)
        amount=np.maximum(slope-.84,0)**2*np.exp(-((x-960)/(200+.5*y))**2)*np.minimum(1,y/80)*43
    else:
        a=im[510:]
        y,x=np.ogrid[:570,:1920]
        y=y.astype('f')
        x=x.astype('f')
        stripe=x-(u*2600-340)+.38*(y-135)
        amount=39*np.exp(-(stripe/178)**2)*np.clip((y-165*((x-960)/960)**2-34)/55,0,1)
    for k,mul in enumerate((1,.86,.66) if fx!='steam' else (1,.98,.95)):
        a[:,:,k]=np.minimum(255,a[:,:,k]+amount*mul)
    return im.tobytes()
def picture(d,root,c,f,out):
    output=[engine(),'-v','error','-nostdin','-y','-f','rawvideo','-pixel_format','rgb24','-s','1920x1080','-r',str(f),'-i','-','-an','-c:v','libx264','-threads','5','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart','clean.mp4']
    with sp.Popen(output,stdin=sp.PIPE,cwd=out) as enc:
        for i,s in enumerate(d['shots']):
            n=c[i+1]-c[i]
            p=root/s['src']
            video='start' in s
            if not video and p.suffix.lower() not in {'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff'}:
                raise ValueError('Video shots need start and end: '+str(p))
            # First isolate a 16:9 view, then align its measured crest without stretching.
            h=s.get('apex',.505)
            z=max(.505/h,.495/(1-h),s.get('zoom',1))
            if z>4: raise ValueError('Reframe plate before rendering: '+str(p))
            w=int(np.ceil(120*z))*16
            top=round(w*9/16*h-545.4)
            top=max(0,min(top,w*9//16-1080))
            vf=f'scale={w}:{w*9//16}:force_original_aspect_ratio=increase,crop={w}:{w*9//16},crop=1920:1080:(iw-1920)/2:{top}:exact=1,setsar=1,format=rgb24'
            if video:
                source_len=s['end']-s['start']
                vf=f"trim=start={s['start']}:end={s['end']},settb=1/60000,setpts=(PTS-STARTPTS)*{n/(f*source_len):.10f},fps={f},"+vf
            args=[engine(),'-v','error','-nostdin','-threads','2','-i',str(p),'-an','-filter_threads','2','-vf',vf,'-frames:v',str(n if video else 1),'-f','rawvideo','-']
            with sp.Popen(args,stdout=sp.PIPE) as dec:
                for j in range(n):
                    if video or not j:
                        frame=dec.stdout.read(1920*1080*3)
                        if len(frame)!=1920*1080*3:
                            if j and video and not frame and n-j<=2: frame=last
                            else: raise ValueError(f'Incomplete source {p} at shot {i+1}, frame {j}')
                        last=frame
                    enc.stdin.write(effect(frame,s.get('fx','still'),j/f,j/max(1,n-1)))
            if dec.returncode: raise RuntimeError(f'Decode failed at shot {i+1}')
            print(f'{i+1:02} / {len(c)-1}: {s["name"]}',flush=True)
    if enc.returncode: raise RuntimeError('Video encoder failed')
    indices=[(l+r-1)//2 for l,r in zip(c,c[1:])]
    cols=min(len(indices),5 if len(indices)<=25 else 6)
    expr='+'.join(f'eq(n,{x})' for x in indices)
    ff('-i','clean.mp4','-vf',f"select='{expr}',scale=384:216,tile={cols}x{int(np.ceil(len(indices)/cols))}:padding=3:color=0x141923",'-frames:v',1,'-q:v',2,'storyboard.jpg',cwd=out)
def verify(out,c,f):
    stats={}
    for name in ('clean','film','labels'):
        file=out/(name+'.mp4')
        a=np.frombuffer(ff('-i',file,'-vf','scale=96:54,format=gray','-an','-fps_mode','passthrough','-f','rawvideo','-',raw=True),np.uint8).reshape(-1,5184)
        if len(a)!=c[-1]: raise RuntimeError(f'Frame count {name}: {len(a)} expected {c[-1]}')
        stats[name]={'frames':len(a)}
        if name=='clean':
            changes=np.abs(np.diff(a.astype('float32'),axis=0)).mean(axis=1)
            stats[name]['inspect_unplanned_changes']=[int(k+1) for k in np.flatnonzero(changes>15) if k+1 not in c]
            stats[name]['inspect_weak_cuts']=[int(k) for k in c[1:-1] if changes[k-1]<2]
        else:
            pcm=np.frombuffer(ff('-i',file,'-map','0:a:0','-ac',1,'-ar',12000,'-f','f32le','-',raw=True),dtype='<f4')
            if abs(len(pcm)/12000-c[-1]/f)>.09 or not len(pcm) or np.max(np.abs(pcm))<.002: raise RuntimeError(f'Audio check failed: {name}')
            stats[name]['sound_seconds']=round(len(pcm)/12000,3)
    (out/'checks.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    print(stats)
def build(d,root,c,f,out):
    m=d['music']
    duration=c[-1]/f
    if 'file' in m:
        src=root/m['file']
        ff('-i',src,'-ss',m.get('start',0),'-t',duration,'-map','0:a:0','-ac',2,'-ar',48000,'-c:a','pcm_s16le',out/'score.wav')
        import wave
        with wave.open(str(out/'score.wav')) as w:
            if w.getnframes()/w.getframerate()<duration-.02: raise ValueError('Music excerpt too short')
    else: compose(out/'score.wav',c,f,m)
    picture(d,root,c,f,out)
    for name,track in [('film','poem'),('labels','names')]:
        ff('-i','clean.mp4','-i','score.wav','-map','0:v','-map','1:a','-vf','ass='+track+'.ass',
           '-af',f'afade=t=in:d=0.012,afade=t=out:st={max(0,duration-.6)}:d=0.6,loudnorm=I=-14:TP=-2:LRA=11,apad',
           '-t',duration,'-threads',5,'-preset','veryfast','-crf',16,'-pix_fmt','yuv420p','-c:v','libx264','-c:a','aac','-b:a','224k','-ar',48000,'-movflags','+faststart',name+'.mp4',cwd=out)
    verify(out,c,f)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['plan','build','music','video'])
    ap.add_argument('source',type=Path)
    ap.add_argument('--limit',type=float,default=60)
    ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    src=args.source.resolve()
    if args.mode in ('music','video'):
        scan(src,args.mode,args.limit)
        return
    d=json.loads(src.read_text(encoding='utf-8-sig'))
    root=src.parent
    c,f=check(d,root,args.mode=='build')
    out=(args.out or root/(args.mode+'-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))).resolve()
    out.mkdir(parents=True,exist_ok=False)
    print(out,flush=True)
    design(d,c,f,out)
    if args.mode=='build': build(d,root,c,f,out)
if __name__=='__main__': main()
