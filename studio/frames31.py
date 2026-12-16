"""Select complete, already composed SimSun outer contours by IDS operator and slot."""
from collections import Counter,defaultdict
from functools import lru_cache
import json
from core import D,e,extract
from core import checked,required
from axis30 import model

# Zero-based contour indices in the verified SimSun family, grouped by IDS order.
preferred={'魎':('⿺鬼兩',[[3,4,5,6,7,8],[0,1,2]]),
           '䫹':('⿺風工',[[0,1,2,3],[4]])}
# Separate contours only. The upright in 𢎟 is fused with the bow.
rare={'𰲤':('⿸虍㚔',[[0,2],[1]]),'㕚':('⿼叉丶',[[0,1,2],[3]]),'斗':('⿽十⺀',[[2],[0,1]]),
      '𠥼':('⿽十十',[[0],[1]]),'㦰':('⿽戈从',[[0,1],[2,3]]),
      '氷':('⿽水丶',[[0,1],[2]]),'𫝄':('⿽人㇒',[[1],[0]])}

@lru_cache(1)
def candidates():
    slots=defaultdict(list)
    for host,ids,_,indices,boxes,scores,loops in json.loads((D/'corpus21/pool.json').read_text('utf8')):
        if ids[0] in e.OPENINGS:
            slots[ids[:2]].append((host,ids,indices,boxes,scores[0],tuple(loops[0])))
    return slots

@lru_cache(128)
def native_inserts(font,key,insert):
    found=[]
    for host,(ids,idx) in rare.items():
        if ids!=key+insert or hasattr(font,'compatible') and not font.compatible(host):continue
        p=extract(font,host,idx[1])
        found.append((host,p,[len(p.value)]))
    for host,ids,indices,boxes,_,loops in candidates().get(key,[]):
        if ids!=key+insert:continue
        if hasattr(font,'compatible') and not font.compatible(host):continue
        rings=font.contours(host)[0]
        if sorted(indices[0]+indices[1])!=list(range(len(rings))):continue
        p=extract(font,host,indices[1])
        if list(e.box(p))!=boxes[1] or font.loops(p)!=font.loops(font.outline(insert)[0]):continue
        found.append((host,p,[len(p.value)]))
        if len(found)==2:break
    return found

@lru_cache(128)
def native_frames(font,key,insert):
    rows=candidates().get(key,[])
    guide=model()['positions'].get(key)
    def score(row):
        host,_,_,boxes,sim,_=row
        deviation=sum(abs(a-b) for a,b in zip(boxes[1],guide[5:])) if guide else 0
        # Prefer the primary SimSun face over Extension B for comparable matches.
        return row[1]!=key+insert,sim-deviation*.0003+.05*(ord(host)<65536)
    choices=[]
    for host,(ids,idx) in {**preferred,**checked,**rare}.items():
        if host=='𰲤' and ids!=key+insert:continue
        if ids.startswith(key):
            choices.append((host,ids,idx,None,1,None))
    if rows:
        mode=Counter(r[-1] for r in rows).most_common(1)[0][0]
        expected=required.get(key[0]+'1'+key[1],mode)
        choices.extend(sorted((r for r in rows if r[-1]==expected and r[4]>=.60),key=score,reverse=True))
    found=[]
    for host,ids,idx,boxes,_,loops in choices:
        if any(row[2]==host for row in found):continue
        if hasattr(font,'compatible') and not font.compatible(host):continue
        rings=font.contours(host)[0]
        if sorted(idx[0]+idx[1])!=list(range(len(rings))):continue
        frame=extract(font,host,idx[0])
        if loops and (font.loops(frame)!=loops or list(e.box(frame))!=boxes[0]):continue
        inside=e.box(extract(font,host,idx[1]))
        # The previous insert defines the opening, but a short insert such as
        # 工 does not use all the space available for a denser replacement.
        if guide:
            inside=[(a+b)/2 for a,b in zip(inside,guide[5:])]
        found.append((frame,[e.box(frame),inside],host))
        if host in preferred or len(found)==3:break
    return found

# Right-hand enclosures and the actual ink that originally occupied the opening.
# Keep all outlines in their original em coordinates until the two sides meet.
right_slots={
    '虍':[('㯭','男',[1],[2,3,4,5,6,7]),('𣖪','木',[0],[2]),
          ('𱤞','冏',[0],[2,3,4,5]),('䶥','且',[7],[8,9,10,11]),
          ('榩','文',[0],[1,2,3]),('𣙁','旦',[0],[1,3,4,5])],
    '广':[('𪲝','木',[0,1],[2]),('𣖸','辛',[1],[2,3,4]),('椨','付',[0],[1,2,3]),
          ('𨌮','氐',[7,8],[0,1,6]),('桩','土',[0,1],[2]),('𣵄','木',[1,5],[0])]
}
