"""Short instrumental cue. No sampled recordings. Each attack is placed by frame."""
import wave
import numpy as np

SR=48000
PALETTES={
    'river':(62,[0,7,12,14,12,7,9,4,2,7,4,2],.62,.65),
    'hearth':(60,[0,4,7,9,7,12,9,4,7,2,4,0],.8,.47),
    'forge':(50,[0,7,3,10,12,15,14,7,3,5,7,0],.32,1.15),
    'mist':(57,[12,10,7,5,7,3,5,7,12,15,10,7],.78,.38)
}
def compose(path,frames,fps,config):
    root,motif,brightness,weight=PALETTES[config.get('palette','river')]
    root=int(config.get('root',root))
    motif=config.get('motif',motif)
    if not 30<=root<=78 or not motif or any(abs(x)>36 for x in motif):
        raise ValueError('Invalid motif or root')
    rng=np.random.default_rng(config.get('seed',43))
    total=frames[-1]/fps
    out=np.zeros((round(total*SR),2))
    def layer(at,signal,pan=0):
        i=round(at*SR)
        k=min(len(signal),len(out)-i)
        if k>0: out[i:i+k]+=signal[:k,None]*np.sqrt([1-pan,1+pan])
    def time(d):
        return np.arange(round(d*SR))/SR
    def note(at,pitch,amp,dur,pan=0,sustain=False):
        t=time(dur)
        hz=440*2**((pitch-69)/12)
        p=2*np.pi*hz*t
        if sustain:
            env=np.sin(np.pi*t/dur)**.85
            y=np.sin(p+.14*np.sin(17*t))+.35*np.sin(2.002*p)+.22*np.sin(.998*p)
        else:
            env=(1-np.exp(-t/.006))*np.exp(-4.6*t/dur)
            y=np.sin(p)+.4*np.sin(1.001*p)+brightness*np.exp(-5*t)*(np.sin(2.002*p)+.6*np.sin(3.01*p)+.3*np.sin(5.04*p))
        layer(at,amp*y*env,pan)
    def hit(at,amp,big):
        t=time(1 if big else .38)
        v=52 if big else 91
        p=2*np.pi*(v*t+1.15*(1-np.exp(-42*t)))
        env=(1-np.exp(-900*t))*np.exp(-(6 if big else 13)*t)
        y=np.sin(p)+.44*np.sin(1.594*p)+.24*np.sin(2.18*p)
        y+=rng.normal(0,.29,len(t))*np.exp(-120*t)
        layer(at,amp*weight*y*env)
    def chime(at,pitch,gain):
        t=time(2.9)
        hz=440*2**((pitch-69)/12)
        env=1-np.exp(-480*t)
        y=sum(w*np.sin((hz*r+det)*2*np.pi*t)*np.exp(-(1.7+.48*r)*t)
              for r,w,det in [(1,1,0),(1,.55,.86),(2.03,.26,0),(2.67,.14,0),(4.04,.2,0)])
        layer(at,gain*env*y,.4)
    def swell(at,length,amt):
        t=time(length)
        noise=rng.standard_normal(len(t))
        noise=np.convolve(noise,np.hanning(31)/8,'same')
        layer(at,amt*noise*(t/length)**3.2,-.18)
    last=frames[-2]/fps
    for k,t in enumerate(np.arange(0,max(.1,last),3.4)):
        note(t,root-24+[0,-3,5,-5][k%4],.13,4.3,-.12,True)
        note(t,root-12+[7,4,0,2][k%4],.074,4.8,.2,True)
    for k,part in enumerate((.09,.32,.68,.88,1.)):
        onset=min(frames[:-1],key=lambda f:abs(f/fps-last*part))/fps
        if onset<=.8: continue
        chime(onset,root+([12,19,14,19,12][k]),.06+.035*k/4)
        swell(onset-.74,.74,.07 if part<1 else .12)
    if last>2.0:
        # An answering high register with a slow pitch rise, pitched from the local motif.
        for i,t in enumerate(np.arange(.14,last-1.2,4.1)):
            x=time(min(last-t,3.2))
            hz=440*2**((root+motif[(i*4+1)%len(motif)]+12-69)/12)
            vib=.0037*np.sin(32*x)
            angle=2*np.pi*hz/SR*np.cumsum(1+vib-.085*np.exp(-14*x))
            tone=np.sin(angle)+.21*np.sin(2*angle)+.12*np.sin(3*angle)
            layer(t,.067*tone*np.sin(np.pi*x/(len(x)/SR))**1.35,-.28)
    tick=-1
    j=0
    for i,frame in enumerate(frames[:-1]):
        t=frame/fps
        final=i==len(frames)-2
        if final:
            hit(t,.68,True)
            for off,vl in [(-24,.18),(-12,.14),(0,.15),(7,.085),(12,.06)]:
                note(t,root+off,vl,min(5,total-t+.2))
            break
        if i:
            hit(t,.49 if i%4==1 else .21+.075*t/total,i%4==1)
            z=time(.085)
            layer(t,.049*np.sin(2*np.pi*(780+60*(i%4))*z)*np.exp(-70*z),.18*(-1)**i)
        if t-tick>.39 or i==0:
            pitch=root+motif[j%len(motif)]
            note(t,pitch,.145 if i else .23,1.95 if i else 3.8,(-1)**j*.22)
            if i%4==1: note(t,root-12,.095,2.2)
            tick=t
            j+=1
    dry=out.copy()
    for d,vol in [(.071,.14),(.127,.105),(.235,.09),(.36,.06),(.51,.038)]:
        n=round(SR*d)
        if len(out)>n: out[n:]+=vol*dry[:-n,::-1]
    fade=min(len(out),int(.55*SR))
    out[-fade:]*=np.linspace(1,0,fade)[:,None]
    out=np.tanh(out*1.6)
    with wave.open(str(path),'wb') as w:
        w.setparams((2,2,SR,0,'NONE',''))
        w.writeframes((out*27600/max(.001,np.max(np.abs(out)))).astype('<i2').tobytes())
