"""Optical alignment in SimSun design units. Never exchange the supplied outline."""
import json
from functools import lru_cache
from core import D,e
from core import mask,np
from core import points,replace
from core import contours

@lru_cache(1)
def model():
    return json.loads((D/'axis30.json').read_text('utf8'))

def moments(a):
    y,x=np.nonzero(a)
    if not len(x):return None
    k=1000/len(a)
    return np.array([(x.mean()+.5)*k,1000-(y.mean()+.5)*k,x.std()*k,y.std()*k])

def hook(p):
    # Locate the short horizontal cap between the two quadratic sides of a rising hook.
    # Return its indices within the original pen so off-curve points can follow it.
    xy=points(p)
    k=0
    for j,(op,pts) in enumerate(p.value):
        if op=='lineTo' and j and j+1<len(p.value):
            prev,following=p.value[j-1],p.value[j+1]
            if prev[0]==following[0]=='qCurveTo' and 2<=len(prev[1])<=4 and 2<=len(following[1])<=4:
                i=k-1
                start=i-len(prev[1]);end=k+len(following[1])
                x,y=xy[i];dx,dy=xy[k]-xy[i]
                if (6<=dx<=34 and abs(dy)<2 and 12<x-xy[start,0]<135 and
                    12<xy[end,0]-x<140 and y-xy[start,1]>38 and y-xy[end,1]>32
                    and abs(x-xy[i-1,0])<26 and abs(xy[k+1,0]-xy[k,0])<26
                    and xy[i-1,1]<y and xy[k+1,1]<y):
                    return start,i,k,end
        k+=len(pts)

def lift(p,q,char,check):
    # Match corresponding on/off-curve points. Leave the counter, long stem and
    # exit of the bend in place. Never raise a cap past the supplied outline.
    mark=hook(p)
    if not mark or len(p.value)!=len(q.value):return q
    u,i,k,v=mark
    xy=points(q);a=points(p)
    l,b,r,t=e.box(q)
    if xy[i,0]<l+.6*(r-l) or not 8<xy[u,1]-b<65 or xy[i,1]<=max(xy[u,1],xy[v,1]):return q
    caps=model()['caps']
    height,nib,h,foot=caps.get(char,caps['*'])
    target=min(height*np.clip(((t-b)/h)**.35,.72,1.18),.42*(t-b),a[i,1]-a[u,1])
    rise=min(target-(xy[i,1]-xy[u,1]),75)
    if rise<5:return q
    delta=np.zeros_like(xy)
    # Thicken a flattened base only when the incoming vertical is identifiable.
    base=0
    if u>=4 and abs(xy[u-1,1]-xy[u,1])<4 and xy[u-1,0]+50<xy[u,0] and xy[u-3,1]>xy[u,1]+15:
        base=np.clip(foot-(xy[u,1]-b),0,15)
        delta[u-2:u,1]=base
        delta[u-3,1]=min(base*1.5,max(0,xy[u-4,1]-xy[u-3,1]-10))
    delta[u:i+1,1]=base+rise*np.clip((xy[u:i+1,1]-xy[u,1])/(xy[i,1]-xy[u,1]),0,1)
    delta[k:v,1]=(base+rise)*np.clip((xy[k:v,1]-xy[v,1])/(xy[k,1]-xy[v,1]),0,1)
    delta[v,1]=base
    delta[k,0]=np.clip(nib-(xy[k,0]-xy[i,0]),-4,4)
    for factor in (1,.6,.3):
        trial=replace(q,xy+factor*delta)
        if np.allclose(e.box(q),e.box(trial),atol=.1) and check(q,trial):return trial
    return q

def openings(p):
    holes=[b for b,q in contours(p) if e.Face.loops(q)[0]]
    if len(holes)==4:
        return np.sort(np.array([b[1::2] for b in holes]),axis=0).reshape(2,2,2).mean(1).ravel()

def door(p):
    src=openings(p)
    if src is None:return p
    # Only reallocate the four counters. Leave the long feet and closing hook intact.
    dst=np.array(model()['door'])
    xy=points(p)
    xy[:,1]+=np.interp(xy[:,1],np.r_[300,src,950],np.r_[0,dst-src,0])
    return replace(p,xy)

def balance(key,parts):
    center=model()['mass'].get(key)
    if center is None:return parts
    p=e.combine(parts)
    m=moments(mask(p,200))
    if m is None:return parts
    l,b,r,t=e.box(p)
    delta=np.clip((center-m[:2])*.65,-21,21)
    dx,dy=np.clip(delta,[16-l,16-b],[984-r,984-t])
    return [e.transform(q,dx=dx,dy=dy) for q in parts]

def align(op,parts,chars,boxes):
    rules=model()['positions']
    if op in e.OPENINGS:
        rule=rules.get(op+chars[0])
        if not rule:return False
        boxes[0][:]=rule[1:5]
        boxes[1][:]=rule[5:]
        return True
    pair=model()['pairs'].get(op+chars[0]+chars[-1]) if len(chars)==3 else None
    if pair:
        boxes[:]=[b.copy() for b in pair]
        return False
    axis=int(op in '⿰⿲')
    for j,(p,ch,box) in enumerate(zip(parts,chars,boxes)):
        rule=rules.get(op+str(j)+ch)
        if not rule:continue
        n,lo,hi,center,spread=rule
        if hi-lo<120 or box[axis+2]-box[axis]<150:continue
        m=moments(mask(p,160))
        if m is None:continue
        a,b=e.box(p)[axis::2]
        # A light correction from ink moments keeps a protruding tip from
        # pulling the body away from its axis. Bound adjustments for variants.
        ratio=(m[axis]-a)/(b-a)
        width=hi-lo
        width+=.25*np.clip(spread*(b-a)/max(1,m[axis+2])-width,-80,80)
        mid=(hi+lo)/2+.45*np.clip(center-(lo+ratio*width),-60,60)
        mid=np.clip(mid,32+width/2,968-width/2)
        if max(abs(mid-500),abs(width-908))<18:continue
        weight=min(1,n/10)
        box[axis]=46+weight*(mid-width/2-46)
        box[axis+2]=954+weight*(mid+width/2-954)
    return False
