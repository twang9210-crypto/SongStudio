"""Measure the optical axis independently of ink centroid and spread."""
import json
from pathlib import Path
from functools import lru_cache
import numpy as np
from core import mask,e
from core import contours

@lru_cache(1)
def model():
    return json.loads(Path(__file__).with_name('geometry37.json').read_text('utf8'))

def measure(a):
    # Use the median midpoint of occupied rows for the visual body axis.
    y,x=np.nonzero(a)
    if not len(x):return None
    scale=1000/len(a)
    lines=a[a.any(1)]
    axis=(len(a)+np.median(lines.argmax(1)-lines[:,::-1].argmax(1)))*scale/2
    return np.array([axis,(x.mean()+.5)*scale,1000-(y.mean()+.5)*scale,
                     x.std()*scale,y.std()*scale])

def shape(a):
    # Width and height, then the four outer reaches on the lower and upper faces.
    y,x=np.nonzero(a)
    if not len(x):return None
    q=a[y.min():y.max()+1,x.min():x.max()+1]
    h,w=q.shape
    out=[1000*w/len(a),1000*h/len(a)]
    for section in (q[:max(1,h//3)],q[-max(1,h//3):]):
        lines=section[section.any(1)]
        for m in (lines,lines[:,::-1]):
            out.append((.5-np.percentile(m.argmax(1),15)/w)*1000)
    return np.array(out)

def classify(key,a):
    v=shape(a)
    if v is None:return []
    bucket=model()['profiles'].get(key)
    tags=[]
    if bucket:
        n,m,d=bucket
        for j,names in enumerate([('窄','寬'),('扁','高'),('左上收','左上伸'),('右上收','右上伸'),('左下收','左下伸'),('右下收','右下伸')]):
            if abs(v[j]-m[j])>=max(30 if j<2 else 55,.65*d[j]):
                tags.append(names[int(v[j]>m[j])])
    if key[2:] in ('木','禾','大','人','火','又','文','支'):
        # Extent of the right limb below the crossbar. Never infer a change
        # of character or invent a different stroke from the class label.
        tags=[t for t in tags if not t.startswith('右下')]
        tags.insert(0,'右下伸展' if v[5]>245 else '右下短收')
    return tags or (['常形'] if bucket else ['樣本少'])

def inner_axes(p):
    holes=[b for b,r in contours(p) if e.Face.loops(r)[0]]
    while holes:
        top=max(b[3] for b in holes)
        row=[b for b in holes if b[3]>=top-20]
        yield (min(b[0] for b in row)+max(b[2] for b in row))/2
        holes=[b for b in holes if b[3]<top-20]

def mouth_axis(p):
    return next(inner_axes(p),None)

SUPPORTS=('口','目','日','田','貝','員','見','足')

def facing(a,b):
    # Along common scanlines, measure from ink edge to ink edge.
    common=a.any(1)&b.any(1)
    return (a[:,::-1].argmax(1)+b.argmax(1)-a.shape[1])[common]*5

def stack_space(upper,base):
    a,b=mask(upper,200),mask(base,200)
    gaps=facing(a.T,b.T)
    if len(gaps)<5:return
    y,x=np.nonzero(a)
    # The tightest approach alone misses a large patch of empty paper.
    return np.r_[np.percentile(gaps,[10,50,75]),(x.max()-x.min()+1)*5,
                 (x.mean()+.5)*5,np.mean(a|b)*1000]

def shoulder_space(left,right):
    a,b=mask(left,200),mask(right,200)
    y,x=np.nonzero(a)
    v,u=np.nonzero(b)
    h=y.max()-y.min()+1
    cut=y.min()+h//2
    gaps=facing(a[cut:],b[cut:])
    if not len(gaps):return
    return np.array([gaps.min(),(u.max()-u.min()+1)*5,500*(v.max()-v.min()+1)/h,
                     (y.max()-v.max())*5])

@lru_cache(1)
def spaces():
    return json.loads(Path(__file__).with_name('spaces41.json').read_text('utf8'))

def joint_space(upper,base,shoulders,support):
    score=0.
    stats={}
    rows=[('stack',stack_space(upper,base))]
    if shoulders:rows.append(('arm',shoulder_space(*shoulders)))
    for key,value in rows:
        if value is None:continue
        ref=spaces()[key]
        drift=np.abs(value-ref['median'])/ref['scale']
        # A sparse upper pair naturally has long open channels. Cap the
        # contribution from the wide tail of its facing-gap distribution.
        if key=='stack':drift[1:3]=np.minimum(1.5,drift[1:3])
        score+=float(np.maximum(0,drift-.55).sum())
        stats[key]=np.rint(value).astype(int).tolist()
    if support in spaces()['supports']:
        center,scale=spaces()['supports'][support]
        a,b=e.box(upper),e.box(base)
        sizes=np.array([a[3]-a[1],b[2]-b[0]])
        score+=float((abs(sizes-center)/scale).sum())*2
    return score,stats

def structural(op,parts,keys=()):
    images=[mask(p,120) for p in parts]
    whole=measure(np.logical_or.reduce(images))
    if whole is None:return 0,{}
    count,center,spread=model()['stats'][op]
    # Small groups supply a reference, never a strong correction.
    strength=min(1,count/60)
    delta=np.maximum(0,np.abs(whole-center)-np.maximum(10,np.array(spread)*.38))
    cost=strength*float(delta@[.28,.22,.22,.16,.16])
    labels=[];centers=[]
    for j,(key,a) in enumerate(zip(keys,images)):
        labels.append(classify(key,a))
        if labels[-1][0] in ('右下伸展','右下短收'):
            # Near the lower branch, test whether its neighbour actually
            # occupies the space to the right. A free corner permits a sweep.
            y,x=np.nonzero(a)
            mid=(x.min()+x.max())//2
            row=y.min()+round(.62*(y.max()-y.min()))
            blocked=any(b[row:y.max()+1,mid:min(len(a),x.max()+16)].any()
                        for k,b in enumerate(images) if k!=j)
            if (labels[-1][0]=='右下伸展')==blocked:cost+=13
        m=measure(a)
        if m is not None:centers.append(m)
    details={}
    if op in '⿱⿳' and len(centers)==len(parts):
        # Compare every line against the body axis, not just the first two.
        cost+=.12*sum(max(0,abs(v[0]-whole[0])-36) for v in centers)
        if keys[-1][2:] in SUPPORTS+('邑',):
            mouth=mouth_axis(parts[-1])
            if mouth is not None:
                cost+=1.2*max(0,abs(mouth-500)-9)
                mid=sum(e.box(parts[0])[::2])/2
                ink=centers[0][1]
                details.update(supportAxis=round(mouth),upperMid=round(mid),upperInk=round(float(ink)))
                if keys[-1][2:] in ('田','目','貝','見','日'):
                    axes=list(inner_axes(parts[-1]))
                    details['rowAxes']=[round(x) for x in axes]
                    cost+=.6*max(0,max(axes)-min(axes)-6)
                if keys[0][2:].startswith(('⿰','⿲')):
                    cost+=.35*max(0,abs(mid-mouth)-10)+.18*max(0,abs(ink-mouth)-18)
    return float(cost),dict(axis=round(float(whole[0])),inkCenter=np.rint(whole[1:3]).astype(int).tolist(),
        spread=np.rint(whole[3:]).astype(int).tolist(),samples=count,variants=labels,**details)

def balance_native(op,parts,targets,fixed,pinned):
    # In a row, allow staggered heights. In a stack, align the body axes.
    # The chosen font outline is translated, never stretched here.
    if op not in '⿰⿱⿲⿳' or not fixed:return parts
    axis=int(op in '⿰⿲')
    out=parts.copy()
    for j in fixed:
        if j in pinned:continue
        p=parts[j]
        m=measure(mask(p,120))
        if m is None:continue
        a,b=e.box(p)[axis::2]
        lo,hi=targets[j][axis::2]
        if axis:
            if abs(hi-lo-908)<1:continue
            shift=(lo+hi-a-b)*.28
        else:
            shift=((lo+hi)/2-m[0])*.42
        if abs(shift)<5:continue
        shift=np.clip(shift,max(-15,18-a),min(15,982-b))
        out[j]=e.transform(p,dy=shift) if axis else e.transform(p,dx=shift)
    return out
