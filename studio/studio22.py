"""Local-only material picker. The client sends source references, never font programs."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Lock
from io import BytesIO
from html import escape
import sys,webbrowser,base64,json
from core import OUT,D,e,extract,restore,vectorpath
from round22 import compose_fixed,adjust_stage,proportion,cv2,np,OPS22,inspect
from functools import lru_cache
from axis30 import align
from frames31 import native_frames,native_inserts,right_slots
from parts32 import plain,options,original_options,labels,arrange,plans,spacing
from codes34 import identify,subtract
from special34 import preset,turn
from geometry37 import structural,balance_native,mouth_axis,SUPPORTS,joint_space
from round22 import clear,stems,shape_ok,warp,points,replace,resize_part,features,stroke_checks

font=e.Face('宋體')
import fontcheck35
font_warnings=fontcheck35.check(e,font)
api_lock=Lock()
samples=json.loads((OUT/'示範材料.json').read_text('utf8'))
bottom_axis=json.loads((D/'bottom_axis.json').read_text('utf8'))
@lru_cache(72)
def groups(c):
    if len(c)!=1:raise ValueError('請輸入一個母字')
    rings=font.contours(c)[0]
    bodies={i:[i] for i,(_,p) in enumerate(rings) if font.loops(p)==(0,1)}
    for j,((l,b,r,t),p) in enumerate(rings):
        if j in bodies:continue
        parents=[]
        for i in bodies:
            (x,y,u,v),_=rings[i]
            if x<=l+1 and y<=b+1 and u>=r-1 and v>=t-1:parents.append(((u-x)*(v-y),i))
        if not parents:raise ValueError('孔位無法歸組，請改貼黑白圖')
        bodies[min(parents)[1]].append(j)
    return [extract(font,c,idx) for idx in bodies.values()]

def pasted(encoded):
    raw=base64.b64decode(encoded,validate=True)
    if len(raw)!=512*512:raise ValueError('圖片尺寸不符')
    a=np.frombuffer(raw,dtype='uint8').reshape(512,512)
    contours,h=cv2.findContours((a>127).astype('uint8'),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    if not contours or len(contours)>120:raise ValueError('請貼乾淨的黑字白底圖')
    p=e.RecordingPen()
    for i,path in enumerate(contours):
        q=cv2.approxPolyDP(path,.72,True).reshape(-1,2).astype(float)
        if len(q)<3:raise ValueError('有過小碎點，請先清理或提供較大圖片')
        q[:,1]=512-q[:,1];q*=1000/512
        if (cv2.contourArea(q.astype('float32'),oriented=True)>0)!=(h[0,i,3]>=0):q=q[::-1]
        p.moveTo(tuple(q[0]))
        for pt in q[1:]:p.lineTo(tuple(pt))
        p.closePath()
    if len(p.value)>1500:raise ValueError('圖片邊界太複雜，請改貼乾淨字圖')
    return p

def resolve(item):
    if 'sample' in item:
        m=samples[item['sample']]['materials'][item['i']]
        return extract(font,m['host'],m['indices'])
    if 'bitmap' in item:return pasted(item['bitmap'])
    if 'pick' not in item:
        c=item['char']
        if not isinstance(c,str) or len(c)!=1 or c.isspace():raise ValueError('每格請輸入一個字')
        if c=='⺀':return e.combine(groups('斗')[:2])
        return font.outline(c)[0]
    gg=groups(item['char']);idx=sorted(set(item['pick']))
    if not idx or min(idx)<0 or max(idx)>=len(gg):raise ValueError('尚未選取完整部件')
    return e.combine([gg[i] for i in idx])

def layout(d):
    base={k:v for k,v in d.items() if k!='edits'}
    stages,w,warnings=base_layout(json.dumps(base,ensure_ascii=False))
    edits=d.get('edits',{})
    if not edits:return stages,w
    stages=stages.copy()
    for key,boxes in edits.items():
        if key not in ('0','1','2','3'):raise ValueError('微調稿號不符')
        i=int(key)
        label,parts,report=stages[i]
        adjusted,r=adjust_stage(parts,report,boxes,[x.get('tag','') for x in d['materials']],[(0,1)] if d['op']=='⿻' else ())
        r['geometry']=edited_geometry(d,adjusted,report['lengths'])
        r['flags'].extend(warnings)
        stages[i]=(label,adjusted,r)
    return stages,w

def trial_boxes(op,parts,chars):
    original=proportion(op,parts,'')
    bounds=[list(b) for b in original]
    framed=align(op,parts,chars,bounds)
    if op=='⿱' and chars[1] in bottom_axis:
        for draft in (bounds,original):draft[1][0],draft[1][2]=bottom_axis[chars[1]]['x']
    return bounds,original,framed and op in '⿴⿵⿶⿷⿼'

def nested_choices(report):
    # Keep the inner outline, layer boundaries and provenance together.
    variants=[]
    for hosts,parts,lengths,notes in report.get('_variants',[]):
        code='〈'+'·'.join(h or '原' for h in hosts)+'〉'
        variants.append((code,e.combine(parts),lengths,notes))
    return variants

@lru_cache(48)
def upper_pairs(ch):
    # Same-position shoulders and the space occupied by their original partner.
    original=options(font,'⿱1'+ch,'')
    if not original:return []
    pairs=[]
    for host,arm,slot in [('賃',[0],[1]),('賲',[1],[0,2]),('貨',[0],[1]),('貸',[8],[0,1])]:
        if hasattr(font,'compatible') and not font.compatible(host):continue
        left=extract(font,host,arm)
        l,b,r,t=e.box(extract(font,host,slot))
        def distance(row):
            x,y,u,v=e.box(row[1])
            return abs((v-y)-(t-b))+abs((u-x)-(r-l))*.45
        best=None
        for row in sorted(original,key=distance)[:3]:
            donor,p,_=row
            for x in np.arange(l,l+110,10):
                target=[x,b,r,t]
                if clear([left,e.fit_bounds(p,target)],250)<4:continue
                q,_=resize_part(p,list(e.box(p)),target)
                if not shape_ok(p,q) or any(clear([left,q],n)<.014*n for n in (200,500)):continue
                pair=e.combine([left,q])
                ink=structural('⿰',[left,q])[1]['inkCenter'][0]
                score=abs(ink-506)+.22*(x-l)+.06*distance(row)
                if best is None or score<best[0]:
                    notes=[f'左上「亻」取自「{host}」',f'右上「{ch}」取自「{donor}」']
                    best=score,(host+'·'+donor,pair,[len(left.value),len(q.value)],notes)
                break
        if best:pairs.append(best[1])
    return pairs

def fitted_insert(frame,box):
    # Two reviewed 㚔 outlines. Preserve three horizontal bands and the
    # central stem, letting the intervening white space absorb compression.
    l,b,r,t=box
    tall=t-b>1.25*(r-l)
    if tall:
        host,idx='𦁑',[2,0]
        bars=[(38,40),(33,35),(1,3)]
        stem=(46,41)
    else:
        host,idx='𰲤',[1]
        bars=[(43,45),(38,40),(11,13)]
        stem=(51,46)
    if hasattr(font,'compatible') and not font.compatible(host):return
    p=extract(font,host,idx)
    xy=points(p)
    if len(xy)!=(71 if tall else 70):return
    x0,y0,x1,y1=e.box(p)
    a,c=xy[list(stem),0]
    width=np.clip(stems(frame)[1],48,c-a)
    # Keep the long stem centred under 大. Allow extra room for the shoulders
    # only if the frame's descending stroke clears the insert at both scales.
    for extra in (24,0,-18,-36,-54):
        start=l-extra
        mid=(start+r)/2
        pos=xy.copy()
        pos[:,0]=np.interp(xy[:,0],[x0,a,c,x1],[start,mid-width/2,mid+width/2,r])
        ys=[y0];dest=[b]
        for i,j in bars:
            hi,lo=xy[[i,j],1]
            center=b+(t-b)*((hi+lo)/2-y0)/(y1-y0)
            ys.extend([lo,hi]);dest.extend([center-(hi-lo)/2,center+(hi-lo)/2])
            # Leave the apex and slope of each triangular serif intact.
            pos[i:j,0]=pos[j,0]+(xy[i:j,0]-xy[j,0])*min(.86,(r-start)/540)
        for i,j in ([(25,24),(56,55),(50,49)] if tall else [(4,3),(61,60),(55,54)]):
            pos[j,0]=pos[i,0]+.9*(xy[j,0]-xy[i,0])
        pos[:,1]=np.interp(xy[:,1],ys+[y1],dest+[t])
        q=replace(p,pos)
        if shape_ok(p,q) and all(clear([frame,q],n)>=.012*n for n in (200,500)):
            return host,q

@lru_cache(64)
def right_enclosures(outer,inner,legacy=False):
    # Fit the insert in its final space. The enclosure is already a right form.
    rows=right_slots[outer]
    exact=[row for row in rows if row[1]==inner]
    candidates=[]
    for host,ch,idx,inside in exact+[r for r in rows if r[1]!=inner]:
        if hasattr(font,'compatible') and not font.compatible(host):continue
        frame=extract(font,host,idx)
        opening=extract(font,host,inside)
        source=host
        p=opening
        if ch!=inner:
            inserts=native_inserts(font,'⿸'+outer,inner)
            if inserts:source,p,_=inserts[0]
            else:source,p='',resolve(dict(char=inner))
        bounds=[list(e.box(frame)),list(e.box(opening))]
        fitted=fitted_insert(frame,bounds[1]) if inner=='㚔' and ch!=inner and not legacy else None
        if fitted:
            source,p=fitted
            bounds[1]=list(e.box(p))
        drafts,j=compose_fixed('⿸',[frame,p],['',''],boxes=bounds,chars=['',inner],
                               native=True,fixed={1} if ch==inner or fitted else set())
        _,pair,report=drafts[j]
        # The right group is deliberately off-centre. Check the axis after
        # adding the left component, but reject local damage immediately.
        if set(report['flags'])-{'重心偏移'}:continue
        if p is not pair[1] and any(row['warn'] for row in stroke_checks(p,pair[1])):continue
        # A free area on the left of this frame belongs to the other radical.
        if np.max(np.abs(np.subtract(e.box(pair[1]),bounds[1])))>70:continue
        code=host if ch==inner else f'{host}·{source or "原"}'
        notes=[f'右側「{outer}」取自「{host}」']
        if source:notes.append(f'內件「{inner}」取自「{source}」')
        candidates.append((code,e.combine(pair),[len(q.value) for q in pair],notes))
        if len(candidates)==4:break
    return candidates

def level_cap(source,placed):
    # A solitary roof bar with two underside runs meeting the descending stroke.
    xy,_,_,tips,bands=features(source)
    if len(tips)!=1 or len(bands)!=2:return
    i,j,k=tips[0]
    if xy[j,1]!=xy[:,1].max() or i<5 or k+1>=len(xy):return
    if not all(i in band and i-1 in band for band in bands):return
    low=[i-5,i-4,i-3,k,k+1]
    if np.ptp(xy[low,1])>.1 or xy[i,0]-xy[i-1,0]<350:return
    q=points(placed)
    y=np.median(q[low,1])
    q[low,1]=y
    q[[i-1,i],1]=y+np.clip(xy[i,1]-xy[k,1],24,28)
    q[i-2,1]=y+.85*(xy[i-2,1]-xy[k,1])
    scale=np.clip((q[j,1]-y)/(xy[j,1]-xy[k,1]),.72,1)
    q[[i,j],0]=q[k,0]+scale*(xy[[i,j],0]-xy[k,0])
    cap=replace(placed,q)
    if shape_ok(source,cap) and np.allclose(e.box(cap),e.box(placed)):return cap

def nested_weight(original,placed,lengths,others,shoulder=False):
    # The median for the combined character can hide thin strokes in one layer.
    before=split_layers([original],lengths)
    layers=split_layers([placed],lengths)
    for k,(p,q) in enumerate(zip(before,layers)):
        if shoulder and k==1:
            cap=level_cap(p,q)
            if cap and all(clear([layers[0],cap],n)>=.012*n for n in (200,500)):
                layers[k]=q=cap
        source=np.array(stems(p))
        widths=np.array(stems(q))
        weak=(source>=[19,41]) & (source<=[34,70]) & (widths>0) & (widths<source*.81)
        if not weak.any():continue
        xy=points(q)
        if len(xy)>350 or len(xy)!=len(points(p)):continue
        ref=e.fit_bounds(warp(p,e.box(q)),e.box(q))
        # Only move across the thin strokes, keeping the adjacent layer in place.
        diff=(points(ref)-xy)*weak[::-1]
        neighbors=layers[:k]+layers[k+1:]
        for amount in (1,.85,.65,.5,.45,.35):
            v=replace(q,xy+amount*diff)
            if np.abs(np.array(stems(v))-source)[weak].sum()>=np.abs(widths-source)[weak].sum():continue
            group=e.combine(layers[:k]+[v]+layers[k+1:])
            if not shape_ok(p,v) or not shape_ok(original,group):continue
            if any(min(clear([group,*others],n),clear([v,e.combine(neighbors)],n))<n*.009 for n in (200,500)):continue
            layers[k]=v
            break
    return e.combine(layers)

@lru_cache(8)
def base_layout(source):
    d=json.loads(source)
    op=d['op']
    if op not in OPS22 or len(d['materials'])!=(3 if op in '⿲⿳' else 1 if op in '⿾⿿' else 2):
        raise ValueError('構形與部件數不符')
    if not all(d['materials']):raise ValueError('請補齊所有部件')
    outer=d['materials'][0]
    boxes=d.get('boxes')
    profile=d.get('profile','')
    pp=[];warnings=[];lengths=[];sources=[]
    fixed=set()
    choices=[]
    nested={}
    tags=[x.get('tag','') if x else '' for x in d['materials']]
    special=preset(font,plain(d),groups) if boxes is None and not profile else None
    if special:
        layers,counts,note=special
        lengths=[len(p.value) for p in layers]
        start=0
        for count in counts:
            pp.append(e.combine(layers[start:start+count]))
            start+=count
        sources.append(note)
    elif op=='㇯':
        c,remove=map(plain,d['materials'])
        if len(c)!=1 or len(remove)!=1:raise ValueError('減件請填一個母字和一個要去掉的部件，或改用圈取。')
        p,note=subtract(font,c,groups(c),remove)
        l,b,r,t=e.box(p)
        p=e.transform(p,dx=500-(l+r)/2,dy=500-(b+t)/2)
        pp=[p];lengths=[len(p.value)];sources.append(note)
        tags=tags[:1]
    elif op in '⿾⿿⿻':
        for x in d['materials']:
            if 'op' in x:
                stages,j=layout(x)
                _,parts,r=stages[j]
                layers=split_layers(parts,r['lengths'])
                sources.extend(r['sources'])
                warnings.extend(r['flags'])
            else:layers=[resolve(x)]
            if op!='⿻':layers=[turn(p,op) for p in layers]
            pp.append(e.combine(layers))
            lengths.extend(len(p.value) for p in layers)
        sources.append({'⿾':'左右鏡像','⿿':'旋轉 180°','⿻':'自由疊放，允許交筆。按「拖動微調」分別定位。'}[op])
    if pp:
        report=inspect(pp,pp,tags,[(0,1)] if op=='⿻' else ())
        report.update(lengths=lengths,sources=sources)
        report['geometry']=structural(op,pp)[1]
        report['flags'].extend(warnings)
        return [('輪廓定位',pp,report)]*4,3,warnings
    if d['op'] in labels and boxes is None and not profile:
        for j,x in enumerate(d['materials']):
            k=plain(x)
            choices.append(options(font,d['op']+str(j+1)+k,tags[j]) if k else [])
            if (op=='⿱' and j==0 and len(k)==3 and k.startswith('⿰亻') and not tags[j]
                    and plain(d['materials'][1]) in SUPPORTS):
                pairs=upper_pairs(k[2])
                if pairs:
                    stages,child=layout(x)
                    pairs=pairs+nested_choices(stages[child][2])
                    choices[j]=[c[:3] for c in pairs]
                    nested[j]={c[0]:c[3] for c in pairs}
            if op=='⿰' and j==1 and len(k)==3 and k[0]=='⿸' and k[1] in right_slots and not tags[j]:
                donors=d.get('donors')
                if donors and (len(donors)!=2 or not donors[1] or donors[1].startswith('〈')):continue
                right=right_enclosures(k[1],k[2])
                if k[2]=='㚔' and donors and donors[1] not in {c[0] for c in right}:
                    right=right_enclosures(k[1],k[2],True)
                if right:
                    choices[j]=[c[:3] for c in right]
                    nested[j]={c[0]:c[3] for c in right}
                    if plain(d['materials'][0])=='車' and not tags[0] and (not hasattr(font,'compatible') or font.compatible('轤')):
                        car=extract(font,'轤',[10,11,12,13,14])
                        choices[0]=choices[0]+[('轤',car,[len(car.value)])]
    frame=None
    if (d['op'] in e.OPENINGS and boxes is None and not profile and outer and
            isinstance(outer.get('char'),str) and not set(outer)-{'char','tag'} and len(outer['char'])==1):
        inner=d['materials'][1] or {}
        insert=inner.get('char','') if 'pick' not in inner else ''
        frames=native_frames(font,d['op']+outer['char'],insert)
        frame=frames[0] if frames else None
        if not frame:sources.append(f'「{outer["char"]}」未找到同位外件，沿用原排法')
    for i,x in enumerate(d['materials'],1):
        if not x:raise ValueError('請補齊所有部件')
        if i==1 and frame:
            p,boxes,host=frame
            pp.append(p)
            sources.append(f'外件「{outer["char"]}」取自「{host}」')
            lengths.append([len(p.value)])
            continue
        if choices and choices[i-1]:
            _,p,lens=choices[i-1][0]
            pp.append(p)
            lengths.append(lens)
            continue
        if i==2 and frame and d['op']=='⿺' and outer['char']=='風' and plain(x)=='叜':
            p=extract(font,'䬒',[4,5,6,7,8])
            # The higher hook in 䫹 needs clearance below 又. Keep both axes equal.
            q=e.transform(p,.91,.91,970-.91*e.box(p)[2],960-.91*e.box(p)[3])
            pp.append(q)
            lengths.append([len(q.value)])
            sources.append('內件「叜」取自「䬒」')
            fixed.add(1)
            continue
        if 'op' in x:
            stages,chosen=layout(x)
            _,parts,checks=stages[chosen]
            pp.append(e.combine(parts))
            lengths.append(checks['lengths'])
            children=nested_choices(checks) if plain(x) and 'donors' not in x and not checks['flags'] else []
            if len(children)>1 and (choices or frame):
                nested[i-1]={c[0]:c[3] for c in children}
                if choices:choices[i-1]=[c[:3] for c in children]
                else:inserts=[c[:3] for c in children]
            else:sources.extend(checks['sources'])
            warnings.extend(f'第{i}件 · '+msg for msg in checks['flags'])
        else:
            pp.append(resolve(x))
            lengths.append([len(pp[-1].value)])
    if not frame and not profile and d['op']=='⿸' and outer.get('char')=='麻' and 'pick' not in outer:
        profile='麻下'
    chars=None;centered=bool(frame and d['op'] in '⿴⿵⿶⿷')
    if frame:
        chars=['',insert]
    elif boxes is None and not profile:
        chars=[x.get('char','') if 'pick' not in x else '' for x in d['materials']]
        boxes,original,centered=trial_boxes(op,pp,chars)
    search=None
    trials=[]
    requested=list(d.get('donors',[]))
    # Earlier saved drafts had no mother code for a nested group.
    for j in nested:
        if j<len(requested) and not requested[j]:requested[j]=next(iter(nested[j]))
    keys=[op+str(j+1)+plain(x) for j,x in enumerate(d['materials'])]
    stack=op=='⿱' and keys[0][2:].startswith('⿰') and chars and chars[1] in SUPPORTS
    shoulder=stack and keys[0][2:].startswith('⿰亻') and len(keys[0])==5 and 0 in nested
    def evaluate(drafts,index,taken,prior,pieces,locked):
        label,final,report=drafts[3]
        for i,node in enumerate(d['materials']):
            if 'op' not in node or i in locked or not plain(node):continue
            lens=taken[i][1] if i in taken else lengths[i]
            if len(lens)<2:continue
            updated=nested_weight(pieces[i],final[i],lens,final[:i]+final[i+1:],shoulder and i==0)
            if updated.value==final[i].value:continue
            trial=final.copy();trial[i]=updated
            checked=inspect(pieces,trial,tags)
            if set(checked['flags'])-set(report['flags']):continue
            final,report=trial,checked
            drafts[3]=label,final,report
            index=min(range(1,4),key=lambda k:(len(drafts[k][2]['flags']),-k))
        _,result,report=drafts[index]
        loss=0
        for i,node in enumerate(d['materials']):
            if 'op' not in node or i in locked or not plain(node):continue
            lens=taken[i][1] if i in taken else lengths[i]
            for p,q in zip(split_layers([pieces[i]],lens),split_layers([result[i]],lens)):
                for old,new,limit in zip(stems(p),stems(q),(21,43)):
                    if new and limit<=old<=limit*1.65:loss+=max(0,limit-new)
        if loss>=8 and '粗細待核' not in report['flags']:report['flags'].append('內層筆畫偏細')
        prior+=3*loss
        score,metrics=spacing(op,result,report) if op in labels else (0,dict(gap=report['gap']))
        cost,geometry=structural(op,result,keys)
        # Full-height and prepared tops have incomparable initial box costs.
        if shoulder:prior=3*loss
        for i,(p,q) in enumerate(zip(pieces,result)):
            if i in locked or p is q:continue
            if np.allclose(np.subtract(e.box(p)[2:],e.box(q)[2:]),np.subtract(e.box(p)[:2],e.box(q)[:2])):continue
            # One weak stroke counts even if the rest of this layer is sound.
            prior+=sum(18 for row in stroke_checks(p,q) if row['warn'])
        if stack:
            arms=split_layers([result[0]],taken[0][1]) if shoulder and 0 in taken else None
            space,stats=joint_space(*result,arms,chars[1])
            geometry['whiteSpace']=stats
            cost+=space*5
        report['geometry']=geometry
        metrics.update(geometry)
        trials.append(((len(report['flags']),round(prior+score+cost,1)),drafts,index,taken,metrics))
    if any(choices):
        counts=[len(original_options(font,k,t)) if len(k)>2 else 0 for k,t in zip(keys,tags)]
        seen=[set() for _ in choices]
        def candidates():
            ranked=plans(op,choices,pp,boxes,keys,counts)
            if not shoulder or not choices[1]:
                yield from ranked
                return
            # Cross the best supporting base with the other upper designs,
            # including the uncompressed layouts that require final fitting.
            rows=list(ranked)
            tried=set()
            for row in rows:
                a,b=[item[0][0] for item in row[2]]
                if a in seen[0] and (b in seen[1] or len(tried)>=len(choices[0])+2):continue
                tried.add((a,b))
                yield row
            if not trials:return
            best=min(trials,key=lambda t:t[0])[3]
            short=min(choices[1],key=lambda c:e.box(c[1])[3]-e.box(c[1])[1])[0]
            for row in rows:
                a,b=[item[0][0] for item in row[2]]
                if (a,b) in tried:continue
                if b==best[1][0] or (b==short and a.startswith('〈')) or [a,b]==requested:yield row
        for total,prior,combo in candidates():
            hosts=[c[0][0] if c[0] else '' for c in combo]
            if not shoulder and (len(trials)>=6 or len(trials)>=3 and not min(t[0][0] for t in trials)):
                # Include a different partner in each variable slot of a group.
                varied=(nested or len(combo)>2) and len(trials)<6 and any(
                    len(s)==1 and h not in s for s,h in zip(seen,hosts))
                if hosts!=requested and not varied:continue
            pieces=[c[0][1] if c[0] else pp[j] for j,c in enumerate(combo)]
            bounds,_,centered=trial_boxes(op,pieces,chars)
            targets=[b.copy() for b in bounds]
            locked,taken=arrange(op,combo,pieces,bounds)
            if any(min(b)<0 or max(b)>1000 or min(b[2]-b[0],b[3]-b[1])<20 for b in bounds):continue
            if op=='⿱' and 1 in locked and chars[1] in bottom_axis:
                mid=sum(bottom_axis[chars[1]]['x'])/2
                dx=mid-sum(e.box(pieces[1])[::2])/2
                centered_part=e.transform(pieces[1],dx=dx)
                if min(e.box(centered_part))>=15 and max(e.box(centered_part))<=985:
                    pieces[1]=centered_part
            pinned={1} if op=='⿱' and chars[1] in bottom_axis else set()
            aligned=balance_native(op,pieces,targets,locked,pinned)
            if op=='⿱' and 1 in locked and chars[1] in SUPPORTS and keys[0][2:].startswith(('⿰','⿲')):
                axis=mouth_axis(pieces[1])
                if 0 in locked and 0 in nested:
                    mid=sum(e.box(pieces[0])[::2])/2
                    dx=np.clip(500-mid,-20,20)
                    l,_,r,_=e.box(pieces[0])
                    if l+dx>=15 and r+dx<=985:aligned[0]=e.transform(pieces[0],dx=dx)
                if axis is not None and abs(axis-500)<=30:
                    base=e.transform(pieces[1],dx=500-axis)
                    if 15<=e.box(base)[0] and e.box(base)[2]<=985:aligned[1]=base
            if any(a is not b for a,b in zip(aligned,pieces)):
                placed=[p if i in locked else e.fit_bounds(p,bounds[i]) for i,p in enumerate(aligned)]
                if all(clear(placed,n)>=.012*n for n in (200,500)):pieces=aligned
            drafts,index=compose_fixed(op,pieces,tags,profile,bounds,chars,centered,fixed=locked)
            evaluate(drafts,index,taken,prior+15*(len(taken)-len(locked)),pieces,locked)
            for s,h in zip(seen,hosts):s.add(h)
    elif frame:
        if 1 not in nested:
            inserts=[('',pp[1],lengths[1])]
            if not fixed and len(plain(inner))==1 and not tags[1] and insert:
                inserts+=native_inserts(font,op+outer['char'],insert)
        total=len(frames)*len(inserts)
        for outside,opening,host in frames:
            for code,inside,lens in inserts:
                pieces=[outside,inside]
                bounds,_,_=trial_boxes(op,pieces,[outer['char'],insert])
                bounds[0]=list(e.box(outside))
                # Use this frame's opening, with a small correction for the
                # insert's own optical center. Never stretch an exact native pair.
                locked=fixed.copy()
                if code==host:
                    bounds[1]=list(e.box(inside))
                    locked.add(1)
                else:
                    bounds[1]=list(opening[1])
                    if centered and 1 not in fixed:
                        x0,_,x1,_=e.box(inside)
                        axis=structural(op,[inside])[1].get('axis',(x0+x1)/2)
                        delta=np.clip(((x0+x1)*.5-axis)*.35,-16,16)
                        delta=np.clip(delta,12-bounds[1][0],988-bounds[1][2])
                        bounds[1][0]+=delta;bounds[1][2]+=delta
                drafts,index=compose_fixed(op,pieces,tags,profile,bounds,chars,centered,native=True,fixed=locked)
                # These reviewed layers retain the exact six-unit gap in 𰲤.
                if code==host=='𰲤':
                    for _,parts,report in drafts:
                        if report['gap']>0 and '間距不足' in report['flags'] and all(a is b for a,b in zip(parts,pieces)):
                            report['flags'].remove('間距不足')
                taken={0:(host,[len(outside.value)])}
                if code:taken[1]=code,lens
                prior=0 if code==host=='𰲤' else max(0,18-drafts[index][2]['gap'])+(0 if code==host else 9)
                evaluate(drafts,index,taken,prior,pieces,locked)
                if len(trials)>=6:break
            if len(trials)>=6:break
    if frame or any(choices):
        if not trials:raise ValueError('找不到能放入字面的部件組合，請改用圈取。')
        recommended=min(range(len(trials)),key=lambda i:trials[i][0])
        records=[]
        for rank,a,j,t,m in trials:
            hosts=[t[i][0] if i in t else '' for i in range(len(pp))]
            records.append(dict(hosts=hosts,flags=a[j][2]['flags'].copy(),cost=rank[1],**m))
        best=next((i for i,r in enumerate(records) if r['hosts']==requested),recommended)
        if 'donors' in d and records[best]['hosts']!=requested:
            raise ValueError('指定母字現已不可用，請重新輸入組字式。')
        _,stages,w,taken,_=trials[best]
        search=dict(total=total,chosen=best,recommended=recommended,trials=records)
        if len(trials)>1:
            search['previews']=[[vectorpath(p) for p in a[j][1]] for _,a,j,_,_ in trials]
        original_lengths=lengths.copy()
        for j,(host,lens) in taken.items():
            lengths[j]=lens
            name=plain(d['materials'][j])
            if j in nested:sources.extend(nested[j][host])
            elif frame and j==0:sources[0]=f'外件「{name}」取自「{host}」'
            elif frame:sources.append(f'內件「{name}」取自「{host}」')
            else:sources.append(f'{labels[op][j]}件「{name}」取自「{host}」')
        variants=[]
        for n in [best]+[i for i in range(len(trials)) if i!=best]:
            _,a,j,t,_=trials[n]
            if a[j][2]['flags']:continue
            ls=sum([t[k][1] if k in t else original_lengths[k] for k in range(len(pp))],[])
            notes=[]
            for k,(host,_) in t.items():
                if k in nested:notes.extend(nested[k][host])
                else:notes.append(f'{labels.get(op,"外內")[k]}件「{keys[k][2:]}」取自「{host}」')
            variants.append((records[n]['hosts'],a[j][1],ls,notes))
        stages[w][2]['_variants']=variants
    else:
        stages,w=compose_fixed(op,pp,tags,profile,boxes,chars,centered,native=bool(frame),fixed=fixed)
    lengths=sum(lengths,[])
    if chars and not frame and not any(choices) and stages[w][2]['flags']:
        # Do not trade a clean draft for newly touching or damaged strokes.
        old,k=compose_fixed(d['op'],pp,tags,profile,original)
        if not old[k][2]['flags']:stages,w=old,k
    for _,placed,report in stages:
        report['flags'].extend(warnings)
        report.update(lengths=lengths,sources=sources)
        if 'geometry' not in report:report['geometry']=structural(op,placed,keys)[1]
        if search:report['search']=search
    return stages,w,warnings

def leaf_materials(node):
    if 'op' not in node:
        yield node
        return
    for child in node['materials'][:1] if node['op']=='㇯' else node['materials']:
        yield from leaf_materials(child)

def overlap_pairs(d):
    pairs=[]
    def visit(x,start):
        if 'op' not in x or x['op']=='㇯':return start+1
        end=start
        for child in x['materials']:
            mid=end
            end=visit(child,mid)
            if x['op']=='⿻':
                pairs.extend((i,j) for i in range(start,mid) for j in range(mid,end))
        return end
    visit(d,0)
    return pairs

def split_layers(parts,lengths):
    # Placement moves control points, preserving command order and contour boundaries.
    commands=e.combine(parts).value
    layers=[]
    start=0
    for n in lengths:
        p=e.RecordingPen()
        p.value=commands[start:start+n]
        if len(p.value)!=n or p.value[-1][0]!='closePath':raise ValueError('部件輪廓無法分層')
        layers.append(p)
        start+=n
    if start!=len(commands):raise ValueError('部件輪廓數量不符')
    return layers

def edited_geometry(d,parts,lengths):
    keys=[d['op']+str(j+1)+plain(x) for j,x in enumerate(d['materials'])]
    if d['op']=='⿱' and keys[0][2:].startswith('⿰') and keys[1][2:] in SUPPORTS:
        layers=split_layers(parts,lengths)
        parts=[e.combine(layers[:-1]),layers[-1]]
        g=structural(d['op'],parts,keys)[1]
        arms=layers[:2] if len(layers)==3 and keys[0][2:].startswith('⿰亻') else None
        g['whiteSpace']=joint_space(*parts,arms,keys[1][2:])[1]
        return g
    return structural(d['op'],parts,keys if len(parts)==len(keys) else ())[1]

def api(route,d):
    if route=='/code':
        return dict(code=identify(font,d['char'],groups(d['char']),d['pick']))
    if route=='/glyph':return [vectorpath(p) for p in groups(d['char'])]
    if route=='/sample':
        c=d['char'];fixture=samples[c]
        return dict(op=fixture['op'],profile=fixture['profile'],materials=[dict(sample=c,i=i,tag=x['tag'],name=x['name']+' 取自 '+x['host']) for i,x in enumerate(fixture['materials'])])
    if route=='/preview':return vectorpath(resolve(d))
    if route!='/compose':raise ValueError('構形不符')
    # Retain the old outer-box format for saved drafts and the classic editor.
    stages,w=layout({k:v for k,v in d.items() if k not in ('layered','inner')})
    nested=d.get('layered') and any('op' in m for m in d['materials'])
    if nested:
        leaves=list(leaf_materials(d))
        tags=[m.get('tag','') for m in leaves]
    out=[]
    for j,(label,parts,r) in enumerate(stages):
        r={k:v for k,v in r.items() if k!='_variants'}
        if nested:
            parts=split_layers(parts,r['lengths'])
            r=dict(r,boxes=[list(e.box(p)) for p in parts])
            if str(j) in d.get('inner',{}):
                parts,r=adjust_stage(parts,r,d['inner'][str(j)],tags,overlap_pairs(d))
                r['geometry']=edited_geometry(d,parts,r['lengths'])
        if len(parts)==len(r['lengths']):
            r['flags']=r['flags'].copy()
            r['strokeChecks']=[]
            for i,(leaf,part) in enumerate(zip(leaf_materials(d),parts),1):
                c=plain(leaf)
                if not c or c not in ('羊','辛','半','幸','平','丰','干','王'):continue
                if hasattr(font,'compatible') and not font.compatible(c):continue
                source=font.outline(c)[0]
                search=r.get('search')
                if search and i==len(parts) and d['op'] in '⿰⿸':
                    pair=plain(d['materials'][1]) if d['op']=='⿰' else plain(d)
                    host=search['trials'][search['chosen']]['hosts'][-1].split('·')[-1]
                    if pair in ('⿸广'+c,'⿸虍'+c) and host and host!='原':
                        source=next((p for code,p,_ in native_inserts(font,pair[:2],c) if code==host),source)
                rows=stroke_checks(source,part)
                if not rows:continue
                r['strokeChecks'].append(dict(char=c,rows=rows))
                weak=sorted({v['label'] for v in rows if v['warn']})
                if weak:r['flags'].append(f'「{c}」的{"、".join(weak)}粗細待核')
        q=e.combine(parts)
        img=BytesIO()
        e.image(q,200,10).save(img,'PNG')
        out.append(dict(name=label,path=vectorpath(q),inkBox=list(e.box(q)),parts=[vectorpath(p) for p in parts],png=base64.b64encode(img.getvalue()).decode(),**r))
    previews=[]
    for item in out:
        if 'search' in item:
            item['search']=item['search'].copy()
            previews=item['search'].pop('previews',[])
    return dict(stages=out,chosen=w,previews=previews)

def readme():
    guide=(D.parent/'使用說明.txt').read_text('utf-8-sig')
    sections=[]
    for block in guide.strip().split('\n\n'):
        title,_,body=escape(block).partition('\n')
        sections.append(f'<h3>{title}</h3><p>{body}</p>')
    return ''.join(sections).encode()

class Local(BaseHTTPRequestHandler):
    def send(self,status,mime,body):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('X-Frame-Options','DENY')
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        pages={'/':'studio23.html'}
        if self.path not in pages:return self.send_error(404)
        self.send(200,'text/html; charset=utf-8',(D/pages[self.path]).read_bytes().replace(b'FONT_STATUS',('　'.join(font_warnings) or '三個宋體檔案均與基準一致').encode()).replace(b'<!--README-->',readme()))
    def do_POST(self):
        addr='127.0.0.1:'+str(self.server.server_port)
        if self.headers.get('Host')!=addr or self.headers.get('Origin')!='http://'+addr or self.headers.get('Content-Type')!='application/json':return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=1600000:raise ValueError('資料大小不符')
            data=json.loads(self.rfile.read(n))
            with api_lock:result=api(self.path,data)
            body=json.dumps(result,ensure_ascii=False).encode()
        except Exception as err:return self.send(400,'text/plain; charset=utf-8',str(err).encode())
        self.send(200,'application/json; charset=utf-8',body)

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),Local) as server:
        url='http://127.0.0.1:'+str(server.server_port)+'/'
        print(url,flush=True)
        if '--open' in sys.argv:webbrowser.open(url)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
