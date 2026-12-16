"""Fixed material compositor. No font, IDS dictionary or alternative donor lookup in the loop."""
from core import fit,compensate,e,mask,np,cv2,topology,crossings,clear,features,replace,size
from core import stems
from core import complete
from core import contours,crown
from core import warp,points
from axis30 import lift,door,balance

OPS22='⿰⿱⿲⿳⿴⿵⿶⿷⿸⿹⿺⿻⿼⿽⿾⿿㇯'
ACCEPT={'圭提':'末筆有提勢','术點':'右下已收短','點撇':'點撇成組且點向左下',
        '馬':'馬下四點齊','辶':'辶上點在位','言':'言上三橫與口在位','雨頭':'雨頭四短橫在位'}
def bar_opening(frame,p,box):
    # An isolated bar must not expand across the entire opening.
    dims=size(e.box(p))
    if min(dims)*5>=max(dims):return box
    inner=list(box)
    short=int(np.argmin(dims))
    mid=sum(inner[short::2])/2
    half=min(dims[short],size(inner)[short])/2
    inner[short::2]=[mid-half,mid+half]
    ink=mask(frame,250)[::-1]
    if short:ink=ink.T
    used=ink[:,int((mid-half)/4):int((mid+half)/4)+1].any(1)
    ends=np.flatnonzero(used)*4
    runs=[(a+24,b-24) for a,b in zip(ends,ends[1:]) if b-a>=130]
    lo,hi=inner[1-short::2]
    runs=[(max(lo,a),min(hi,b)) for a,b in runs if min(hi,b)-max(lo,a)>=80]
    if runs:inner[1-short::2]=max(runs,key=lambda r:r[1]-r[0])
    return inner

def slabs(op,pp):
    if op in e.OPENINGS:
        x,y,w,h=e.OPENINGS[op]
        return [list(e.box(pp[0])),[1000*x,1000*y,1000*(x+w),1000*(y+h)]]
    n=len(pp)
    d=(930-20*(n-1))/n
    boxes=[]
    for i in range(n):
        x=35+i*(20+d)
        boxes.append([x,46,x+d,954] if op in '⿰⿲' else [46,1000-x-d,954,1000-x])
    return boxes

def proportion(op,pp,profile):
    # Trial envelopes are calibration settings, never measured from the target in this routine.
    if profile=='行中':return [[36,42,305,953],[266,83,667,945],[644,42,962,885]]
    if profile=='雙王':return [[37,168,414,901],[200,50,586,951],[529,130,956,890]]
    if profile=='麻下':return [e.box(pp[0]),[164,47,932,459]]
    if op in e.OPENINGS:return slabs(op,pp)
    a=int(op in '⿱⿳')
    box=slabs(op,pp)
    widths=np.array([size(e.box(p))[a] for p in pp])
    widths=widths**.64
    vals=widths/widths.sum()*(930-22*(len(pp)-1))
    start=35
    for b,v in zip(box,vals):
        b[a],b[a+2]=(1000-start-v,1000-start) if a else (start,start+v)
        start+=v+22
    # Keep the short dimension of a thin bar, including its serif, inside its cell.
    for b,p in zip(box,pp):
        native=size(e.box(p))
        if native[a]*6<native[1-a] and size(b)[a]>native[a]:
            mid=(b[a]+b[a+2])/2
            b[a],b[a+2]=mid-native[a]/2,mid+native[a]/2
    return box

def stretch_inside(p):
    # Expand the interior pair of trees, retaining the upper roof, left sweep and their contours.
    rings=list(contours(p))
    if len(rings)==4 and all(b[0]>110 and b[1]<130 for b,_ in rings[2:]):
        # A whole 麻 has no vacant lower bay. Compress its two trees in place.
        out=[q for _,q in rings[:2]]
        for i,((l,b,r,t),q) in enumerate(rings[2:]):
            # The lower end of the falling stroke now faces the straight wall of 广.
            fitted=fit(q,[l+(54 if i==0 else 20),455,r,t])
            out.append(compensate(q,fitted))
        return e.combine(out)
    xy,rings,*_=features(p)
    out=xy.copy()
    for ring in rings:
        x,y=xy[ring].T
        if x.min()>110 and y.min()>460 and y.max()<875 and np.ptp(y)>45:
            ids=list(ring)
            if ids[-1]+1<len(xy) and np.array_equal(xy[ids[-1]+1],xy[ids[0]]):ids.append(ids[-1]+1)
            out[ids,1]=815+(xy[ids,1]-y.max())*360/np.ptp(y)
    return replace(p,out)

def place_in_gap(p,others,axis,enclosed=False,centered=False):
    # Optimize distance to actual ink. Rectangles are allowed to overlap.
    n=250
    dist=cv2.distanceTransform((~mask(e.combine(others),n)).astype('uint8'),cv2.DIST_L2,5)
    yy,xx=np.where(mask(p,n))
    if not len(xx):return p
    best=None
    sizes=[(v,1) for v in [1,.97,.94,.9,.86,.80,.74,.68,.60]]
    # An isolated enclosing glyph often has a narrower opening than a cut frame.
    if enclosed:sizes.extend((v,u) for u in (.94,.88,.80,.72,.64) for v in (1,.9,.8,.7,.6))
    for scale,cross in sizes:
        sc=np.array([cross,cross],dtype=float);sc[axis]=scale
        x0=(xx.min()+xx.max())/2;y0=(yy.min()+yy.max())/2
        x=np.rint(x0+(xx-x0)*sc[0]).astype(int);y=np.rint(y0+(yy-y0)*sc[1]).astype(int)
        # Search all admissible translations by matching the dilated exterior.
        u,l=x.min(),y.min()
        crop=np.zeros((y.max()-l+1,x.max()-u+1),'uint8')
        crop[y-l,x-u]=1
        overlap=cv2.matchTemplate((dist<4.6).astype('uint8'),crop,cv2.TM_CCORR)
        row,col=np.where(overlap<.5)
        valid=(row>=6)&(col>=6)&(row+crop.shape[0]<=n-6)&(col+crop.shape[1]<=n-6)
        if not valid.any():continue
        row,col=row[valid],col[valid]
        cost=(row-l)**2+(col-u)**2
        if centered:
            cost+=3*((col-u)**2 if axis else (row-l)**2)
        j=np.argmin(cost);v=cost[j]**.5+(2-scale-cross)*92
        if best is None or v<best[0]:
            shift=np.array([x0,n-y0])*(1-sc)+[col[j]-u,l-row[j]]
            best=v,e.transform(p,*sc,*(shift*1000/n))
        if best[0]<4:break
        if best and cross==1 and scale==.60 and not centered:break
    return best[1] if best else p

def interlock_pair(parts,op):
    # Consume excessive facing whitespace without shrinking the whole type body.
    axis=int(op=='⿱')
    if any(size(e.box(p))[axis]*6<size(e.box(p))[1-axis] for p in parts):return parts
    if clear(parts,300)<11:return parts
    for delta in range(60,0,-5):
        test=[]
        for j,p in enumerate(parts):
            b=list(e.box(p))
            if (axis==0)==(j==0):b[axis+2]+=delta
            else:b[axis]-=delta
            test.append(e.fit_bounds(p,b))
        if all(clear(test,n)>=.018*n for n in (200,500)):return test
    return parts

def shape_ok(p,q):
    if len(p.value)!=len(q.value) or e.Face.loops(p)!=e.Face.loops(q) or crossings(p)!=crossings(q):return False
    holes,islands=e.Face.loops(p)
    for n in (200,500):
        before=topology(mask(p,n));after=topology(mask(q,n))
        # A thin source gap can disappear on rasterisation. Recovering that
        # gap is acceptable only if the vector island and hole counts agree.
        if before!=after and after!=(holes+islands,holes):return False
    return True

def requested_form(p,tag):
    # Geometric tests are only for the labelled components in this position.
    if not tag:return ''
    a=mask(e.fit_bounds(p,[50,50,950,950]),200)[10:190,10:190]
    if tag=='圭提':
        ends=[]
        for strip in [a[:,:45],a[:,-45:]]:
            y=np.where(strip)[0]
            if not len(y):return '圭末筆待核'
            ends.append(y.max())
        return '末筆有提勢' if ends[0]-ends[1]>=10 else '圭末橫未提'
    if tag=='术點':
        y=np.where(a[:,131:])[0]
        return '右下已收短' if len(y) and y.max()<134 else '术右捺仍長'
    if tag=='馬':
        return ACCEPT[tag] if complete(e.Face,p) else '馬下四點或內白待核'
    if tag=='雨頭':
        return ACCEPT[tag] if crown(list(contours(p))) else '雨頭短橫待核'
    _,labels,stats,centers=cv2.connectedComponentsWithStats(a.astype('uint8'))
    if tag=='辶':
        ok=len(stats)==3 and centers[1,0]<82 and centers[1,1]<60 and stats[1,4]<stats[2,4]/2
        return ACCEPT[tag] if ok else '辶上點待核'
    if tag=='言':
        bars=[b for b in stats[1:] if b[2]>80 and b[1]<98 and b[3]<50]
        return ACCEPT[tag] if len(bars)==3 and e.Face.loops(p)[0]==1 else '言三橫或口待核'
    if tag=='點撇':
        if len(stats)!=3:return '點撇分組待核'
        small,large=np.argsort(stats[1:,4])+1
        y,x=np.where(labels==small)
        ok=centers[small,0]<centers[large,0] and stats[small,3]<.35*stats[large,3] and np.mean((x-x.mean())*(y-y.mean()))<0
        return ACCEPT[tag] if ok else '點向待核'
    raise ValueError('未知筆形要求')

def inspect(raw,parts,tags,overlap=()):
    q=e.combine(parts)
    if overlap:
        pairs=[(a,b) for i,a in enumerate(parts) for j,b in enumerate(parts) if i<j and (i,j) not in overlap]
    else:pairs=[parts] if len(parts)>1 else []
    gap=round(min(clear(pair,n)*1000/n for pair in pairs for n in (200,500)),1) if pairs else None
    forms=[requested_form(p,t) for p,t in zip(parts,tags) if t]
    flags=[f for f in forms if f not in ACCEPT.values()]
    if gap is not None and gap<9:flags.append('間距不足')
    if min(e.box(q))<10 or max(e.box(q))>990:flags.append('越界')
    if not all(p is r or shape_ok(p,r) for p,r in zip(raw,parts)):flags.append('輪廓或內白變化')
    widths=stems(q)
    if any(v and not lo<=v<=hi for v,lo,hi in zip(widths,[18,36],[33,70])):flags.append('粗細待核')
    yy,xx=np.where(mask(q,400));center=[round((xx.mean()+.5)*2.5),round(1000-(yy.mean()+.5)*2.5)]
    if max(abs(n-500) for n in center)>85:flags.append('重心偏移')
    return dict(boxes=[list(map(round,e.box(p))) for p in parts],gap=gap,stems=widths,center=center,forms=forms,flags=flags)

def taper_sweep(p,q):
    # A 勹 sweep starts at the underside of a long horizontal. Two quadratic
    # flanks meet across a short diagonal cut. Leave the mouth and hook alone.
    xy=points(q)
    start=k=0
    for i,(op,pts) in enumerate(q.value):
        if op=='moveTo':start=k
        k+=len(pts)
        if i<3 or i+1==len(q.value) or op!='lineTo':continue
        bar,inner,_,outer=q.value[i-2:i+2]
        if bar[0]!='lineTo' or inner[0]!=outer[0] or inner[0]!='qCurveTo':continue
        n,m=len(inner[1]),len(outer[1])
        if n not in (2,3) or m not in (2,3):continue
        a,b,c,d=k-2-n,k-2,k-1,k-1+m
        if xy[a-1,0]-xy[a,0]<100 or abs(xy[a-1,1]-xy[a,1])>2:continue
        cut=xy[b]-xy[c]
        width,height=xy[d]-xy[c]
        if not (0<cut[0] and cut[1]<0 and 0<np.linalg.norm(cut)<26 and
                80<width<.72*height and xy[c,1]+85<xy[a,1]<xy[d,1]-45):continue
        # Normalized controls of both sides of the short 丿 in SimSun 敬.
        # Exact half-subdivision keeps TrueType's implicit midpoint and the
        # original command counts used for editing nested layers.
        # A raster-sized clearance can vanish at the cap or at the corner
        # of 口. Shorten the sweep a little in that case, retaining its bow.
        for drop,rise in ((0,0),(8,0),(0,12),(8,12),(0,24),(8,24)):
            out=xy.copy()
            if drop:
                if (not np.array_equal(xy[start],xy[d]) or xy[d,1]>=xy[:,1].max()-1
                    or not xy[start+1,0]>xy[start+2,0]>xy[start,0]):continue
                out[[d,start,start+1,start+2],1]-=drop
            out[c,1]+=rise
            out[b]=out[c]+cut*min(1,6.5/np.linalg.norm(cut))
            for u,v,ratio in [(a,b,(18/37,30/45)),(c,d,(25/35,33/73))]:
                control=out[u]+(out[v]-out[u])*ratio
                if v-u==2:out[u+1]=control
                else:out[u+1:v]=(out[[u,v]]+control)/2
            candidate=replace(q,out)
            if shape_ok(p,candidate) and np.allclose(e.box(candidate),e.box(q)):
                return candidate
    return q

def stacked_bars(p,box):
    # SimSun's separate horizontals have one quadratic lead-in and a
    # triangular ending. Keep both ends rigid and spend the whitespace first.
    if len(p.value) not in (14,21,28):return
    bars=list(contours(p))
    if not 2<=len(bars)<=4:return
    for (l,b,r,t),q in bars:
        if len(q.value)!=7 or r-l<4*(t-b) or len(points(q))!=7:return
        if sum(op=='qCurveTo' for op,_ in q.value)!=1:return
    order=sorted(range(len(bars)),key=lambda j:bars[j][0][1])
    gaps=[bars[j][0][1]-bars[i][0][3] for i,j in zip(order,order[1:])]
    if min(gaps)<=0:return
    l,b,r,t=e.box(p)
    sx=(box[2]-box[0])/(r-l)
    height=box[3]-box[1]
    ink=t-b-sum(gaps)
    scale=min(1,sx,(height-min(14*(len(bars)-1),.16*height))/ink)
    bottom=box[1]
    result=[None]*len(bars)
    for k,j in enumerate(order):
        (x,y,u,v),q=bars[j]
        xy=points(q)
        anchor=np.where(xy[:,0]<(x+u)/2,x,u)
        xy[:,0]=box[0]+(anchor-l)*sx+(xy[:,0]-anchor)*scale
        xy[:,1]=bottom+(xy[:,1]-y)*scale
        result[j]=replace(q,xy)
        bottom+=(v-y)*scale
        if k<len(gaps):bottom+=gaps[k]*(height-ink*scale)/sum(gaps)
    out=e.combine(result)
    if shape_ok(p,out) and np.allclose(e.box(out),box):return out

def parallel_strokes(p,box):
    # For a connected grid, move both edges of each stem by the same
    # distance. Distribute the remaining space between the parallel stems.
    if len(p.value)>65 or e.Face.loops(p)[1]!=1:return
    bounds=e.box(p)
    ratios=size(box)/size(bounds)
    if min(ratios)>=.92:return
    xy=points(p)
    ink=mask(p,500)[::-1]
    for axis,ratio in enumerate(ratios):
        lo,hi=bounds[axis::2]
        start,end=box[axis::2]
        if abs(ratio-1)<.01:
            xy[:,axis]=start+(xy[:,axis]-lo)*ratio
            continue
        across=size(bounds)[1-axis]
        runs=ink.sum(axis)>across*.25
        edges=np.flatnonzero(np.diff(np.r_[False,runs,False]))*2.
        bands=edges.reshape(-1,2)
        widths=bands[:,1]-bands[:,0]
        low,high=(32,76) if axis==0 else (16,34)
        if len(bands)<2 or np.any((widths<low)|(widths>high)):return
        # Keep the triangle with its own stem. Leave plain crossbars thin.
        bands[:,0]=np.maximum(lo,bands[:,0]-6)
        bands[:,1]=np.minimum(hi,bands[:,1]+6)
        for tip in features(p)[3]:
            v=xy[tip,axis]
            for band in bands:
                if v.max()>=band[0] and v.min()<=band[1]:
                    band[:]=min(band[0],v.min()),max(band[1],v.max())
        bands[0,0]=lo
        bands[-1,1]=hi
        spaces=bands[1:,0]-bands[:-1,1]
        if min(spaces)<=0:return
        stretch=1+(end-start-(hi-lo))/spaces.sum()
        if not .24<=stretch<=1.65:return
        target=bands+np.r_[0,np.cumsum(spaces*(stretch-1))][:,None]+(start-lo)
        xy[:,axis]=np.interp(xy[:,axis],bands.ravel(),target.ravel())
    q=replace(p,xy)
    if np.allclose(e.box(q),box) and shape_ok(p,q):return q

def short_marks(xy,runs,bands):
    # A dot or short sweep may be an island or grow out of a horizontal.
    tops={max(xy[g,1]) for g in bands}
    for ring in runs:
        x,y=xy[ring].T
        if 5<=len(ring)<=18 and 45<np.ptp(y)<330 and 35<np.ptp(x)<310:
            if not any(set(g).issubset(ring) for g in bands):yield ring
            continue
        for i,level in enumerate(y):
            if level not in tops:continue
            path=ring[i:]+ring[:i]
            for j,k in enumerate(path[1:],1):
                if xy[k,1]>level:continue
                if (xy[k,1]==level and 4<=j<=15 and 9<=xy[k,0]-x[i]<=105 and
                        55<max(xy[path[:j],1])-level<330 and np.ptp(xy[path[:j+1],0])<310):
                    yield path[:j+1]
                break

def mark_widths(points,on):
    # Flatten quadratic flanks, then take five sections perpendicular to the
    # stroke's long direction. Skip the pointed end and the join to the bar.
    path=[points[0]]
    for i in range(1,len(points)):
        if on[i]:
            if on[i-1]:path.append(points[i])
            continue
        end=points[(i+1)%len(points)]
        if not on[(i+1)%len(points)]:end=(points[i]+end)/2
        t=np.arange(1,9)[:,None]/8
        path.extend((1-t)**2*path[-1]+2*t*(1-t)*points[i]+t*t*end)
    v=np.array(path)
    lo,hi=np.percentile(v[:,1],[15,85])
    axis=v[v[:,1]>=hi].mean(0)-v[v[:,1]<=lo].mean(0)
    if np.linalg.norm(axis)<10:return
    axis/=np.linalg.norm(axis)
    a,b=v@axis,v@np.array([-axis[1],axis[0]])
    ends=np.linspace(a.min(),a.max(),9)[2:-2,None]
    da,db=np.roll(a,-1)-a,np.roll(b,-1)-b
    hit=(a>ends)!=((a+da)>ends)
    vals=b+db*(ends-a)/np.where(da==0,1,da)
    if np.any(hit.sum(1)!=2):return
    return np.ptp(vals[hit].reshape(-1,2),axis=1)

def mark_sections(p,xy,runs,bands):
    on=np.array([i==len(pts)-1 for _,pts in p.value for i in range(len(pts))])
    for group in short_marks(xy,runs,bands):
        if not on[group[0]]:continue
        if np.ptp(xy[group,0])<.4*np.ptp(xy[group,1]):continue
        if abs(np.corrcoef(xy[group].T)[0,1])<.28:continue
        widths=mark_widths(xy[group],on[group])
        if widths is not None and widths.min()>3 and 12<np.median(widths)<100:
            yield group,on[group],widths

def stroke_checks(p,q):
    # Only compare corresponding nodes. A replacement donor is checked
    # against its own source outline, never against another glyph's indices.
    if len(p.value)!=len(q.value) or any(a!=b or len(s)!=len(t) for (a,s),(b,t) in zip(p.value,q.value)):return []
    xy,runs,_,_,bands=features(p)
    uv=points(q)
    rows=[]
    def append(label,old,new):
        ratio=new/old
        weak=np.median(ratio)<.60 or np.median(ratio)>1.5
        if len(ratio)>1:
            out=(ratio<.5)|(ratio>1.65)
            weak=weak or np.any(out[:-1]&out[1:])
        rows.append(dict(label=label,original=round(float(np.median(old))),
                         width=round(float(np.median(new))),warn=bool(weak)))
    for g,on,old in mark_sections(p,xy,runs,bands):
        new=mark_widths(uv[g],on)
        if new is None:continue
        dx=np.cov(xy[g].T)[0,1]
        if abs(dx)<50:continue
        append('撇' if dx>0 else '點',old,new)
    # The same opposite-edge detector works for vertical stems after
    # interchanging axes and halving the typical vertical band thickness.
    vertical=features(replace(p,xy[:,::-1]*[1,.5]))[-1]
    for j,groups in enumerate((vertical,bands)):
        for a,b,c,d in groups:
            old=abs(xy[a,j]-xy[c,j])
            widths=abs(uv[[a,b],j]-uv[[d,c],j])
            append('橫' if j else '豎',np.array([old,old]),widths)
    return rows

def restore_marks(p,xy,uv,runs,bands):
    # Shorten along the stroke, but retain weight across it. Anchor the
    # shoulder at its original attachment height, including loop closures.
    for group,on,source in mark_sections(p,xy,runs,bands):
        old=xy[group];new=uv[group].copy()
        width=mark_widths(new,on)
        if width is None or np.median(width/source)>=.79:continue
        scale=np.ptp(new[:,1])/np.ptp(old[:,1])
        if scale<.26:continue
        best=new.copy()
        for factor in (.78,.74,.7,.66):
            center=(old[:,0].max()+old[:,0].min())/2
            shift=(new[:,0].max()+new[:,0].min())/2
            slope=np.polyfit(old[:,1],old[:,0],1)[0]
            mid=np.mean(old[:,1])
            aim=shift+(old[:,0]-center)*factor+slope*(scale-factor)*(old[:,1]-mid)
            best[:,0]=aim+shift-(aim.max()+aim.min())/2
            widths=mark_widths(best,on)
            if widths is None or np.median(widths/source)>1.08:continue
            candidate=uv.copy()
            candidate[group]=best
            for ring in runs:
                start,end=ring[0],ring[-1]+1
                if start in group and end<len(xy) and np.array_equal(xy[start],xy[end]):candidate[end]=candidate[start]
            if shape_ok(p,replace(p,candidate)):
                uv[:]=candidate
                break

def stem_bars(p,box,weight=(26,52)):
    # A shared shaft through 2–4 bars, with a Song terminal on each bar.
    # Find both shaft edges at repeated bar intersections, not by point ID.
    l,b,r,t=e.box(p)
    x,y,u,v=box
    if min(u-x,v-y)<300 or min((u-x)/(r-l),(v-y)/(t-b))>.9:return
    xy,runs,_,tips,bands=features(p)
    levels=sorted(set((min(xy[g,1]),max(xy[g,1])) for g in bands))
    if not 2<=len(levels)<=4 or len(levels)!=len(tips):return
    xs,counts=np.unique(xy[:,0],return_counts=True)
    edges=xs[(counts>=4)&(abs(xs-(l+r)/2)<.11*(r-l))]
    if len(edges)!=2 or not 40<=edges[1]-edges[0]<=68:return
    mid=x+(u-x)*((edges.mean()-l)/(r-l))
    h,w=np.clip(weight,[24,48],[28,54])
    ys=[b];target=[y]
    for (lo,hi),tip in zip(levels,sorted(tips,key=lambda g:xy[g[0],1])):
        if abs(xy[tip[0],1]-hi)>1 or abs(xy[tip[-1],1]-lo)>1:return
        if lo<=ys[-1]:return
        center=y+(v-y)*((lo+hi)/2-b)/(t-b)
        ys.extend([lo,hi]);target.extend([center-h/2,center+h/2])
    ys.append(t);target.append(v)
    target[1]=max(target[1],y+min(10,ys[1]-b))
    target[2]=target[1]+h
    if min(np.diff(target))<4:return
    uv=xy.copy()
    uv[:,0]=np.interp(xy[:,0],[l,*edges,r],[x,mid-w/2,mid+w/2,u])
    uv[:,1]=np.interp(xy[:,1],ys,target)
    for n,(i,j,k) in enumerate(sorted(tips,key=lambda g:xy[g[0],1])):
        scale=min(1,(u-x)/525,(v-y)/510)
        if n+1<len(tips):
            scale=min(scale,(target[2*n+3]-uv[i,1]-12)/(xy[j,1]-xy[i,1]))
        if scale<.48:return
        uv[[i,j],0]=uv[k,0]+(xy[[i,j],0]-xy[k,0])*scale
        if xy[j,1]!=t:uv[j,1]=min(v,uv[i,1]+(xy[j,1]-xy[i,1])*scale)
    restore_marks(p,xy,uv,runs,bands)
    q=replace(p,uv)
    if np.allclose(e.box(q),box) and shape_ok(p,q):return q

def resize_part(p,original,box):
    # Always start at this draft, so a series of drags cannot accumulate distortion.
    if original==box:return p,False
    delta=np.subtract(box,original)
    if np.allclose(delta[:2],delta[2:],atol=1e-6):
        return e.transform(p,dx=delta[0],dy=delta[1]),False
    bars=stacked_bars(p,box) or parallel_strokes(p,box) or stem_bars(p,box,stems(p))
    if bars:return bars,False
    linear=e.fit_bounds(p,box)
    target=np.clip(stems(p),[21,42],[28,58])
    xy,_,_,tips,_=features(p)
    def cost(q):
        width=sum(abs(w-t)/t for w,t in zip(stems(q),target) if w)
        if not tips:return width
        # Penalize stretching the small triangular endings, ignoring translation.
        shift=features(q)[0]-xy
        return width+np.mean([np.ptp(shift[g],axis=0).max() for g in tips])/60
    base=fit(p,box)
    choices=[base,compensate(p,base)]
    # The constrained contour solve is dense. Use the monotone map for long traced paths.
    if len(xy)<=350:choices.insert(0,e.fit_bounds(warp(p,box),box))
    for q in sorted(choices,key=cost):
        q=taper_sweep(p,q)
        if shape_ok(p,q):return lift(p,q,'',shape_ok),False
    return linear,True

def adjust_stage(parts,report,boxes,tags,overlap=()):
    if len(boxes)!=len(parts) or any(len(b)!=4 or not np.isfinite(b).all() or
            min(b)<0 or max(b)>1000 or min(size(b))<1 for b in boxes):
        raise ValueError('微調範圍不符')
    pairs=[resize_part(p,a,b) for p,a,b in zip(parts,report['boxes'],boxes)]
    adjusted=[p for p,_ in pairs]
    check=inspect(parts,adjusted,tags,overlap)
    for i,(_,fallback) in enumerate(pairs,1):
        if fallback:check['flags'].append(f'第{i}件保留縮放輪廓，請核筆形')
        if adjusted[i-1] is not parts[i-1]:
            weak={s['label'] for s in stroke_checks(parts[i-1],adjusted[i-1]) if s['warn']}
            if weak:check['flags'].append(f'第{i}件「{"、".join(sorted(weak))}」粗細待核')
    check.update(boxes=boxes,adjusted=True)
    for key in ('lengths','sources','search'):
        if key in report:check[key]=report[key]
    return adjusted,check

def compose_fixed(op,raw,tags,profile='',boxes=None,chars=None,centered=False,native=False,fixed=()):
    if op not in OPS22 or len(raw)!=(3 if op in '⿲⿳' else 2) or len(raw)!=len(tags):raise ValueError('構形與件數不符')
    if profile and {'行中':'⿲','雙王':'⿲','麻下':'⿸'}.get(profile)!=op:raise ValueError('位置模板不適用')
    if boxes is None:boxes=proportion(op,raw,profile)
    if len(boxes)!=len(raw) or any(len(b)!=4 or min(b)<0 or max(b)>1000 or min(size(b))<20 for b in boxes):raise ValueError('部件框須在字身內，寬高至少 20')
    stages=[]
    def record(name,parts):
        report=inspect(raw,parts,tags)
        stages.append((name,parts,report))
    def place(bounds):
        if op in e.OPENINGS and 1 not in fixed and chars:
            bounds=[bounds[0],bar_opening(raw[0],raw[1],bounds[1])]
        return [p if j in fixed or (native and j==0) else e.fit_bounds(p,b) for j,(p,b) in enumerate(zip(raw,bounds))]
    record('分格起稿',place(slabs(op,raw)))
    parts=place(boxes)
    if op=='⿵' and chars and chars[0]=='門':
        frame=door(parts[0])
        if shape_ok(parts[0],frame):parts[0]=frame
    if profile=='麻下':parts[0]=stretch_inside(parts[0])
    record('調整比例',parts)
    moved=parts.copy()
    if (len(parts)==3 or op in e.OPENINGS) and 1 not in fixed:
        axis=int(op in '⿳⿵⿶⿸⿹⿺⿽')
        moved[1]=place_in_gap(parts[1],parts[:1]+parts[2:],axis,op in e.OPENINGS,centered)
        if native and op=='⿺':
            # Keep the upper right within the original register after clearing the hook.
            l,b,r,t=e.box(moved[1])
            limit=[l,b,min(r,max(boxes[1][2],960)),min(t,max(boxes[1][3],960))]
            inset=e.fit_bounds(moved[1],limit)
            if all(clear([raw[0],inset],n)>=n*.014 for n in (200,500)):moved[1]=inset
    elif op in '⿰⿱' and not fixed:moved=interlock_pair(parts,op)
    record('穿插避讓',moved)
    final=moved.copy()
    for j,(p,q) in enumerate(zip(raw,moved)):
        if (native and j==0) or j in fixed:continue
        bars=stacked_bars(p,e.box(q)) or parallel_strokes(p,e.box(q))
        if not bars and chars and chars[j] in tuple('辛羊半丰幸干平王'):
            bars=stem_bars(p,e.box(q),stems(final[1-j]) if len(final)==2 else stems(p))
        if bars:
            trial=final.copy();trial[j]=bars
            if all(clear(trial,n)>=n*.009 for n in (200,500)):
                final=trial;continue
        base=fit(p,e.box(q)) if not (j==0 and op in e.OPENINGS) else q
        target=np.clip(stems(p),[21,42],[28,58])
        def distance(r):
            return sum(abs(v-t)/t for v,t in zip(stems(r),target) if v)
        choices=[q,base,compensate(p,base)]
        if op in '⿰⿱' and min(distance(x) for x in choices)>.25 and len(features(p)[0])<=350:
            choices.append(e.fit_bounds(warp(p,e.box(q)),e.box(q)))
        for candidate in sorted(choices,key=distance):
            # If the thicker version nearly touches, try a short translation
            # before discarding it for a thinner one. Never move a fixed donor.
            for amount in ((0,4,8,12) if op in '⿰⿱' else (0,)):
                d=amount*(2*j-1)
                v=candidate
                if d:
                    v=e.transform(candidate,dx=d) if op=='⿰' else e.transform(candidate,dy=-d)
                    if min(e.box(v))<12 or max(e.box(v))>988:continue
                trial=final.copy();trial[j]=v
                if shape_ok(p,v) and all(clear(trial,n)>=n*.009 for n in (200,500)):
                    final=trial;break
            else:continue
            break
    if chars:
        for j,(p,q,ch) in enumerate(zip(raw,final,chars)):
            if j in fixed or not ch or size(e.box(q))[1]>.86*size(e.box(p))[1]:continue
            raised=lift(p,q,ch,shape_ok)
            if raised is q:continue
            trial=final.copy();trial[j]=raised
            if all(clear(trial,n)>=n*.009 for n in (200,500)):final=trial
        if not fixed and op in '⿲⿳⿸⿹⿺' and all(chars):
            shifted=balance(op+chars[0],final)
            if shifted is not final and all(clear(shifted,n)>=n*.009 for n in (200,500)):
                final=shifted
    for j,(p,q) in enumerate(zip(raw,final)):
        if j in fixed or (native and j==0):continue
        curved=taper_sweep(p,q)
        if curved is q:continue
        trial=final.copy();trial[j]=curved
        if all(clear(trial,n)>=n*.009 for n in (200,500)):final=trial
    record('校正筆重',final)
    # Stage 1 is a control. Return the latest clean revision, or mark the best available for manual review.
    chosen=min(range(1,4),key=lambda i:(len(stages[i][2]['flags']),-i))
    return stages,chosen
