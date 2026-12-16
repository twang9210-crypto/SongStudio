"""Use native slots before fitting. The glyphs in the corrected library are immutable."""
from contextlib import closing
from functools import lru_cache
from itertools import product
import json,sqlite3,zlib
from core import checked,required
from core import D,e,extract,restore
from round22 import cv2,mask,np,requested_form,ACCEPT
from core import contours
from geometry37 import model as geometry_model,shape

# Reviewed additions to the three representatives per slot. Sub-lists preserve
# the boundaries of editable children even when the whole group is borrowed.
slots=json.loads((D/'slots.json').read_text('utf8'))
extra={
    '⿰1戶':[('所',[[1,2]])],
    '⿰2言':[('䩧',[[4,5,6,7,8]])],
    '⿱2目':[('𥃰',[[0,1,2,3]])],
    '⿱2火':[('𬔲',[[2,3]]),('𬽄',[[1,2]])],
    '⿱1殹':[('贀',[[0,1,2,3,4]])],
    '⿱2鳥':[('鸗',[[7,8,9,10,11,12,13]]),('𲍪',[[1,5,6,7,8,11,16]])],
    '⿱2少':[('𠘔',[[1,3,4,5]])],
    '⿲2圭':[('街',[[2,3]])],
    '⿱1⿰戶攵':[('𢿭',[[1,5],[2,6]])],
    '⿰1⿹耳𤣩':[('𪢧',[[0,1,2,3],[4]])],
    '⿰2𢛳':[('聼',[list(range(9))])],
}
labels={'⿰':'左右','⿱':'上下','⿲':'左中右','⿳':'上中下'}

# The seam detector assigned 亠 to the upper neighbour throughout this family.
# These are the inspected contour indices for 亠, not an added drawing.
crowns={'嵩':[0],'暠':[3,4],'篙':[4],'翯':[0],'蒿':[0],'𩫇':[4],'𪯪':[2],'𮪺':[4],'𲌖':[1]}
def corrected(font,key,host,p):
    if host not in crowns or key[0]!='⿱':return p
    head=extract(font,host,crowns[host])
    if key=='⿱2高' and len(list(contours(p)))==5:
        return e.combine([head,p])
    if key[1]=='1':
        remove=[r.value for _,r in contours(head)]
        return e.combine(a for _,a in contours(p) if a.value not in remove)
    return p

def plain(x):
    if not x or set(x)-{'op','materials','profile','char','tag'} or x.get('profile'):return ''
    if 'op' not in x:
        c=x.get('char')
        return c if isinstance(c,str) and len(c)==1 else ''
    if any(c.get('tag') for c in x['materials'] if c):return ''
    sub=[plain(c) for c in x['materials']]
    return x['op']+''.join(sub) if all(sub) else ''

@lru_cache(1)
def triples():
    out={}
    for host,s,_,idx,_,scores,loops in json.loads((D/'corpus21/pool.json').read_text('utf8')):
        if s[0] not in '⿲⿳':continue
        for j,k in enumerate(s[1:]):
            key=s[0]+str(j+1)+k
            if scores[j]>=.75 and tuple(loops[j])==required.get(key,tuple(loops[j])):
                out.setdefault(key,[]).append((scores[j],host,idx[j]))
    for host,(s,idx) in checked.items():
        if s[0] in '⿲⿳':
            for j,k in enumerate(s[1:]):
                out.setdefault(s[0]+str(j+1)+k,[]).append((1,host,idx[j]))
    return out

@lru_cache(384)
def original_options(font,key,tag):
    candidates=[]
    for host,groups in extra.get(key,[]):
        if not font.compatible(host):continue
        layers=[extract(font,host,g) for g in groups]
        candidates.append((host,e.combine(layers),[len(p.value) for p in layers]))
    if len(key)==3 and key[0] in '⿰⿱':
        for host,idx in slots.get(key,[]):
            if not font.compatible(host):continue
            p=extract(font,host,idx)
            candidates.append((host,p,[len(p.value)]))
    elif len(key)==3:
        for _,host,idx in sorted(triples().get(key,[]),reverse=True)[:5]:
            if not font.compatible(host):continue
            p=extract(font,host,idx)
            candidates.append((host,p,[len(p.value)]))
    if len(key)==3 and key[0]=='⿱':
        candidates=[(h,corrected(font,key,h,p)) for h,p,_ in candidates if h not in '𩫉𱅽']
        candidates=[(h,p,[len(p.value)]) for h,p in candidates if p.value]
    return verified(candidates,key,tag)

def verified(candidates,key,tag):
    if key=='⿱2高':
        candidates=[c for c in candidates if c[0] in crowns and len(list(contours(c[1])))>=6]
    check=tag or {'馬':'馬','言':'言'}.get(key[2:],'')
    if key=='⿱1雨':check='雨頭'
    if check:
        candidates=[c for c in candidates if requested_form(c[1],check) in ACCEPT.values()]
    return candidates

@lru_cache(1)
def positions():
    return json.loads((D/'positions36.json').read_text('utf8'))

@lru_cache(384)
def options(font,key,tag):
    old=original_options(font,key,tag)
    if len(key)!=3 or key[0] not in '⿰⿱' or key in extra:return old
    refs={e.Face.loops(p) for _,p,_ in old}
    added=[]
    for host,idx in positions()['more'].get(key,[]):
        if hasattr(font,'compatible') and not font.compatible(host):continue
        if key[0]=='⿱' and host in '𩫉𱅽':continue
        p=corrected(font,key,host,extract(font,host,idx))
        if not p.value:continue
        if refs and e.Face.loops(p) not in refs:continue
        added.append((host,p,[len(p.value)]))
    return old+verified(added,key,tag)

def span(box,vertical):
    return (1000-box[3],1000-box[1]) if vertical else (box[0],box[2])

def spacing(op,parts,report):
    # Measure neighbouring strokes on common scan lines, including white space
    # inside each part. A bounding-box gap alone misses interlocking tips.
    vertical=op in '⿱⿳'
    bands=[];inside=[]
    for p in parts:
        a=mask(p,250)
        if vertical:a=a.T
        bands.append((a.any(1),a.argmax(1),249-a[:,::-1].argmax(1)))
        y,x=np.where(a)
        gaps=np.diff(x)[np.diff(y)==0]-1
        inside.extend(gaps[(gaps>=3)&(gaps<=36)].tolist())
    typical=float(np.median(inside)*4) if inside else 56
    seams=[]
    for a,b in zip(bands,bands[1:]):
        d=(b[1]-a[2]-1)[a[0]&b[0]]*4
        if len(d):seams.append(round(float(np.percentile(d,20))))
    tight=sum(max(0,20-g) for g in seams)
    loose=sum(max(0,g-max(64,typical*1.25)) for g in seams)
    dx,dy=np.subtract(report['center'],500)
    cost=.17*(abs(dx)+abs(dy))+1.3*tight+.45*loose+.6*max(0,18-(report['gap'] or 0))
    return float(cost),dict(seams=seams,inside=round(typical),gap=report['gap'])

def profile(p,vertical):
    # Boundary of the actual ink, sampled in reading order. Adjacent outlines
    # may interlock when their projections do not touch on the same scan line.
    a=mask(p,250).astype('uint8')
    if vertical:a=a.T
    wide=cv2.dilate(a,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(11,11)))
    first=np.where(a.any(1),a.argmax(1),500)
    last=np.where(wide.any(1),250-wide[:,::-1].argmax(1),-500)
    return first,last

def flexible(c):
    return not c or c[0].startswith('〈')

def line(c,p,b,vertical):
    p=e.fit_bounds(p,b) if flexible(c) else c[1]
    a=mask(p,100)
    y,x=np.nonzero(a)
    center=np.array([x.mean()+.5,x.std(),99.5-y.mean(),y.std()])*10
    return (c,*span(e.box(p),vertical),*profile(p,vertical),center,shape(a))

def plan(combo):
    offsets=[0.]
    for a,b in zip(combo,combo[1:]):
        gap=float((a[4]-b[3]).max()*4)
        if gap<-900:gap=a[2]-b[1]+20
        offsets.append(offsets[-1]+(gap if gap>0 else min(0.,gap+18)))
    l=combo[0][1]
    r=combo[-1][2]+offsets[-1]
    cost=abs(r-l-922)+max(0,r-l-950)*6+sum(abs(x) for x in offsets)*.10
    return cost,offsets,l,r

def plans(op,choices,raw,boxes,keys,counts):
    vertical=op in '⿱⿳'
    lines=[[line(c,c[1] if c else raw[i],boxes[i],vertical) for c in opts or [None]] for i,opts in enumerate(choices)]
    original=[line[:max(1,n)] for line,n in zip(lines,counts)]
    old=min(product(*original),key=lambda combo:plan(combo)[0])
    ranked=[]
    model=positions()
    med=model['med']
    target=None
    if len(keys)==2 and all(k in med for k in keys):
        typical=np.array([med[k] for k in keys])
        adjustment=np.r_[typical.ravel(),1]@model['weights'][op]
        target=typical[:,:4]+adjustment.reshape(2,4)
    def cost(combo):
        size,offsets,l,r=plan(combo)
        # Match the projections facing each neighbour, including BOTH faces of a middle piece.
        if len(combo)==3:
            for j,c in enumerate(combo):
                stats=geometry_model()['profiles'].get(keys[j])
                if stats and c[6] is not None:
                    size+=.15*abs(c[6][int(vertical)]-stats[1][int(vertical)])
            for a,b in zip(combo,combo[1:]):
                gaps=(b[3]-a[4])*4
                shared=gaps[(a[4]>=0)&(b[3]<500)]
                if len(shared)>0:size+=.18*max(0,np.percentile(shared,30)-shared.min()-70)
        if target is None:return size
        centers=np.array([c[5] for c in combo])
        centers[:,2*vertical]+=(np.array(offsets)+(1000-l-r)/2)*(-1 if vertical else 1)
        # Keep the ink of each slot near the position predicted for this partner.
        drift=np.abs(centers-target)@[1,.85,1,.85]
        mismatch=0.
        for i,c in enumerate(combo):
            if not c[0]:continue
            neighbor=model['partners'].get(keys[i]+c[0][0])
            proxy=med.get(keys[1-i][:2]+(neighbor or ''))
            if proxy:
                diff=np.abs(typical[1-i]-proxy)
                mismatch+=min(48,diff@[.05,.1,.05,.1,.15,3,3])
        return .4*size+.6*drift.sum()+mismatch
    for combo in product(*lines):
        ranked.append((float(cost(combo)),combo))
    ranked.sort(key=lambda pair:pair[0])
    # The original combination remains a control even when the new rank is lower.
    yield len(ranked),float(cost(old)),old
    for score,combo in ranked:
        if all(a is b for a,b in zip(combo,old)):continue
        yield len(ranked),score,combo

def arrange(op,best,raw,boxes):
    vertical=op in '⿱⿳'
    best=[line(c[0],raw[i],boxes[i],vertical) if flexible(c[0]) else c for i,c in enumerate(best)]
    _,offsets,l,r=plan(best)
    # Use translation first. Only an overfull line needs narrowing. If an
    # unformed piece is present, let it take up the remaining space.
    spare=922-(r-l)
    flex=[i for i,c in enumerate(best) if flexible(c[0])]
    delta=[0.]*len(best)
    if flex or spare < -34:
        ids=flex or list(range(len(best)))
        length=sum(best[i][2]-best[i][1] for i in ids)
        for i in ids:
            delta[i]=max(-.5,min(.38,spare/length))*(best[i][2]-best[i][1])
    shift=(1000-l-r-sum(delta))/2
    if shift+l<10:
        # Even halving the other piece would clip a very broad donor.
        # Retain the selected forms but use the studio's proportion boxes.
        taken={}
        for i,(candidate,*_) in enumerate(best):
            if candidate:
                host,raw[i],lengths=candidate
                taken[i]=host,lengths
        return set(),taken
    fixed=set()
    taken={}
    for i,(candidate,lo,hi,*_) in enumerate(best):
        start=lo+shift+offsets[i]
        end=start+hi-lo+delta[i]
        if candidate:
            host,p,lengths=candidate
            taken[i]=host,lengths
            raw[i]=p
            if i not in flex:boxes[i]=list(e.box(p))
            if i not in flex and not delta[i]:
                d=start-lo
                raw[i]=e.transform(p,dy=-d) if vertical else e.transform(p,dx=d)
                fixed.add(i)
        if vertical:boxes[i][1],boxes[i][3]=1000-end,1000-start
        else:boxes[i][0],boxes[i][2]=start,end
        shift+=delta[i]
    return fixed,taken
