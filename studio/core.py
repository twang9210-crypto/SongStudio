from pathlib import Path
from itertools import combinations
from fontTools.pens.basePen import BasePen
from shapely.geometry import LinearRing
import engine as e, numpy as np, cv2
D=OUT=Path(__file__).resolve().parent
anchors={'𡱵': [(23, 32), (59, 60), (61, 64), (38, 40), (44, 46)], '歩': [(0, 2), (11, 17), (23, 25), (33, 35)], '鄧': [(15, 23), (3, 4)], '㞒': [(13, 14)], '茍': [(2, 4), (19, 21), (31, 34), (36, 44), (60, 63)], '𠵤': [(2, 5), (25, 27), (30, 32), (39, 42), (58, 61)], '𰠄': [(0, 1), (7, 9), (20, 22), (34, 36), (40, 42), (46, 50), (84, 86), (91, 95), (103, 105)], '侈': [(20, 23), (3, 7)], '意': [(37, 39), (43, 52)], '灸': [(15, 17), (21, 24), (35, 36)], '芥': [(1, 3), (17, 19), (22, 24)]}
checked={'曆': ('⿸厤日', [[0, 1, 2], [3, 4, 5]]), '噟': ('⿸䧹口', [[0, 1, 2, 3, 4, 5], [6, 7]]), '赝': ('⿸雁贝', [[1, 2, 3, 4, 5, 6, 9], [0, 7, 8]]), '蟨': ('⿸厥虫', [[0, 1, 2, 3, 4], [5, 6, 7]]), '𫑑': ('⿺過年', [[0, 1, 4, 5, 6, 7, 8], [2, 3]]), '辬': ('⿲辛文辛', [[2, 3, 4], [0, 1], [5, 6, 7, 8]]), '𥌊': ('⿲辛目辛', [[2, 6, 10], [0, 3, 4, 5], [1, 7, 8, 9]]), '䜌': ('⿲糹言糸', [[0, 11, 12, 13], [1, 2, 3, 4, 5, 6], [7, 8, 9, 10]]), '𧗳': ('⿲彳言亍', [[1, 4], [0, 3, 5, 7, 8, 9], [2, 6]])}
required={'⿴1囗': (1, 1), '⿵1門': (4, 2), '⿺1辶': (0, 2), '⿺1支': (1, 1), '⿲2言': (1, 5), '⿳1吅': (2, 2), '⿳3吅': (2, 2), '⿲1彳': (0, 2), '⿲3亍': (0, 2)}
def extract(f,c,ids):
    if ids is None:return f.outline(c)[0]
    paths=f.contours(c)[0]
    return e.combine(paths[j][1] for j in ids)

def vectorpath(p):
    pen=e.SVGPathPen(None,ntos=lambda n:f'{n:.3f}'.rstrip('0').rstrip('.'))
    p.replay(pen)
    return pen.getCommands()

def restore(val):
    p=e.RecordingPen()
    p.value=[(op,tuple(tuple(pt) if pt else None for pt in args)) for op,args in val]
    return p

def mask(r,n=128):
    return np.array(e.image(r,n).getchannel('A'))>=128

def edge_gap(a,b):
    return float(cv2.distanceTransform((~a).astype(np.uint8),cv2.DIST_L2,5)[b].min())

class Trace(BasePen):
    def __init__(self):
        super().__init__(None)
        self.rings=[]
    def _moveTo(self,a):self.rings.append([a])
    def _lineTo(self,a):self.rings[-1].append(a)
    def _qCurveToOne(self,c,end):
        init=self.rings[-1][-1]
        for t in np.arange(1,33)/32:
            self.rings[-1].append((1-t)**2*np.array(init)+2*(1-t)*t*np.array(c)+t**2*np.array(end))

def crossings(p):
    t=Trace()
    p.replay(t)
    return [j for j,q in enumerate(t.rings) if not LinearRing(q).is_simple]

def topology(ink):
    # Count at the output resolution as well as on the vector paths.
    _,hier=cv2.findContours(ink.astype('uint8'),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    if hier is None:return (0,0)
    return len(hier[0]),int((hier[0,:,3]>=0).sum())

def clear(rr,n):
    return min(edge_gap(a,b) for a,b in combinations([mask(p,n) for p in rr],2))

def stems(p):
    a=mask(p,500).astype('uint8')
    widths=[]
    for q in (a,a.T):
        z=cv2.morphologyEx(q,cv2.MORPH_OPEN,np.ones((1,52),'uint8'))
        # Widths of long horizontal runs, then of long verticals.
        v=np.diff(np.pad(z.astype('i'),((1,1),(0,0))),axis=0).T
        length=(np.where(v==-1)[1]-np.where(v==1)[1])*2
        valid=length[(length>=10)&(length<=104)]
        widths.append(float(np.median(valid)) if len(valid)>30 else 0.)
    return widths

def complete(face, part):
    if face.loops(part)!=(3,5):return False
    n,_,boxes,_=cv2.connectedComponentsWithStats(mask(part,200).astype('uint8'))
    if n!=6:return False
    body,*dots=sorted(boxes[1:],key=lambda b:-b[4])
    return all(y>body[1]+body[3]*.5 and h<body[3]*.32 for x,y,w,h,_ in dots)

def contours(layer):
    group=e.RecordingPen()
    for cmd in layer.value:
        group.value.append(cmd)
        if cmd[0] in ('closePath','endPath'):
            yield e.box(group),group
            group=e.RecordingPen()

def crown(rr):
    # The two rows can straddle the bottom of the central stem. Their centres
    # are a better guide than a horizontal cut through all contour boxes.
    for j,((x,y,u,v),frame) in enumerate(rr):
        if not 24<=len(frame.value)<=31 or u-x<v-y:continue
        cells=[]
        for k,((l,b,r,t),rec) in enumerate(rr):
            if len(rec.value)!=5 or not x<l<r<u:continue
            if not .14<(r-l)/(u-x)<.33 or r-l<3*(t-b):continue
            if -.13<((t+b)/2-y)/(v-y)<.56:
                cells.append(k)
        if len(cells)!=4:continue
        cells.sort(key=lambda k:sum(rr[k][0][1::2]),reverse=True)
        top,bottom=[sorted(row,key=lambda k:rr[k][0][0]) for row in (cells[:2],cells[2:])]
        mid=(x+u)/2
        if not all(rr[l][0][2]<mid<rr[r][0][0] for l,r in (top,bottom)):continue
        if not all(abs(rr[a][0][0]-rr[b][0][0])<.09*(u-x) and rr[a][0][1]>rr[b][0][3]
                   for a,b in zip(top,bottom)):continue
        return j,top+bottom

def points(r):
    return np.array([p for op,pts in r.value for p in pts],dtype=float)

def replace(r,new):
    out=e.RecordingPen()
    k=0
    for op,pts in r.value:
        out.value.append((op,tuple(map(tuple,new[k:k+len(pts)]))))
        k+=len(pts)
    return out

def features(r):
    # Keep the native contour and every off-curve point in its original order.
    xy=points(r)
    ends=[];runs=[];triangles=[];horiz=[];groups=[]
    start=k=0
    for op,pts in r.value:
        if op=='moveTo':start=k
        if op=='closePath':
            last=k-2 if np.array_equal(xy[k-1],xy[start]) else k-1
            if last<k-1:groups.append([start,k-1])
            runs.append(list(range(start,last+1)))
            if last>=start and last==k-1:ends.append((last,start))
        if op=='lineTo':ends.append((k-1,k))
        k+=len(pts)
    for a,b in ends:
        dx,dy=xy[b]-xy[a]
        if abs(dx)>=45 and abs(dy)<.1:horiz.append((a,b))
        # The chisel on a stroke tip and the two flanks of a corner.
        if np.hypot(dx,dy)<22:
            groups.append([a,b])
        if dx>18 and dy>15:
            c=next((v for u,v in ends if u==b),None)
            if c is not None and 27<=xy[c,0]-xy[b,0]<=98 and 29<=xy[b,1]-xy[c,1]<=95:
                triangles.append([a,b,c])
                groups.append([a,b,c])
    # Measure both edges of a regular horizontal, including the inner rim
    # of a counter. Only pair opposed edges with actual x overlap.
    bands=[]
    for (a,b),(c,d) in combinations(horiz,2):
        x,y=xy[[a,b],0],xy[[c,d],0]
        if (x[1]-x[0])*(y[1]-y[0])>=0:continue
        if min(max(x),max(y))-max(min(x),min(y))<23:continue
        if 17<=abs(xy[a,1]-xy[c,1])<=31:bands.append([a,b,c,d])
    return xy,runs,groups,triangles,bands

def size(a):return np.subtract(a[2:],a[:2])

def weighted_fit(r,target):
    # Assign less deformation to densely inked coordinates. Use a monotone map
    # shared by all contours, so a counter cannot move independently of its rim.
    a=mask(r,500)[::-1]
    bounds=e.box(r)
    maps=[]
    for axis in (0,1):
        lo,hi=bounds[axis::2]
        start,end=target[axis::2]
        x=np.linspace(lo,hi,513)
        v=a.mean(axis=axis)[np.clip(((x[1:]+x[:-1])/4).astype(int),0,499)]
        protect=np.minimum(1,v/(.22 if axis==0 else .30))
        weights=1-.85*protect
        scale=(end-start)/(hi-lo)
        widths=1+(scale-1)*weights/weights.mean()
        widths=np.maximum(widths,.38)
        y=np.r_[0,widths.cumsum()]
        maps.append((x,start+(end-start)*y/y[-1]))
    out=e.RecordingPen()
    for cmd,pts in r.value:
        out.value.append((cmd,tuple(None if p is None else tuple(float(np.interp(v,*m)) for v,m in zip(p,maps)) for p in pts)))
    return out

def warp(r,box,c='',*,protect=()):
    extra=[range(a,b+1) for a,b in anchors.get(c,())]+list(protect)
    xy,runs,rigid,tri,bands=features(r)
    if box is None:return r
    a=np.array(e.box(r));b=np.array(box)
    aim=points(weighted_fit(r,box))
    # Allocate height to the three bars and their shoulders first.
    if c=='䇧':
        levels=np.unique(xy[:,1])
        keep=np.zeros(len(levels)-1,bool)
        for g in bands+tri:
            vals=xy[g,1]
            keep|=(levels[:-1]>=vals.min())&(levels[1:]<=vals.max())
        gaps=np.diff(levels)
        free=(b[3]-b[1]-sum(gaps[keep]))/sum(gaps[~keep])
        mapped=b[1]+np.r_[0,np.cumsum(gaps*np.where(keep,1,free))]
        aim[:,1]=np.interp(xy[:,1],levels,mapped)
        aim[41:46,1]+=12
    if c=='𡱵':
        # Give the diagonal hook the clearance lost at the lower crossbar.
        aim[23:33,1]=xy[23:33,1]+b[1]-a[1]-48
        aim[[0,1,65,66,67,68,71],1]+=16
        aim[4:9,0]-=17
        aim[38:41,0]+=30
        aim[37,0]+=33
        aim[43,0]+=26
        aim[44:47,0]+=15
        aim[16:19,0]-=5

        aim[15:20,1]-=4
        aim[10:15,1]+=5
        aim[21:23,1]-=28
        aim[33:35,1]-=33
    if c=='歩':
        aim[20,1]+=24
        aim[27,1]+=24
        aim[32,0]-=19
        aim[33:36,0]-=20
        aim[33:36,1]-=10
    edges=[(u,v) for ring in runs for u,v in zip(ring,ring[1:]+ring[:1])]
    delta=xy.copy()
    for axis in (0,1):
        links=np.arange(len(xy))
        def link(indices):
            ids=np.unique(links[list(indices)])
            if len(ids)>1:links[np.isin(links,ids)]=ids[0]
        for group in rigid:link(group)
        for group in extra:link(group)
        if c=='𡱵' and axis==1:
            for first,end in [(0,1),(10,14),(15,19),(36,41),(42,47)]:link(range(first,end+1))
        for u,v in edges:
            if abs(xy[u,axis]-xy[v,axis])<=4:link((u,v))
        if axis==1:
            for band in bands:link(band)
        # Fit displacement, with one variable per rigid group. Neighbours
        # along the same curve attract one another more at short distances.
        _,idx=np.unique(links,return_inverse=True)
        basis=np.eye(idx.max()+1)[idx]
        norm=np.array([np.linalg.norm(xy[u]-xy[v]) for u,v in edges])
        i,j=np.array(edges).T
        A=(basis[i]-basis[j])*(12/np.maximum(norm,12))[:,None]
        weight=np.where((xy[:,axis]==a[axis])|(xy[:,axis]==a[axis+2]),7.,1.)
        mat=np.vstack([basis*weight[:,None],A])
        y=np.r_[(aim[:,axis]-xy[:,axis])*weight,np.zeros(len(edges))]
        delta[:,axis]=np.linalg.lstsq(mat,y,rcond=None)[0][idx]
    return replace(r,xy+delta)

def compensate(raw,p):
    sc=size(e.box(p))/size(e.box(raw))
    amount=np.minimum([10.,6.],np.maximum(0,1-sc)*[19.,11.])
    if max(amount)<1:return p
    xy,rings,*_=features(p)
    shift=np.zeros_like(xy)
    for g in rings:
        q=xy[g]
        tangent=np.roll(q,-1,axis=0)-q
        normal=tangent[:,::-1]*[-1.,1.]/np.maximum(.01,np.linalg.norm(tangent,axis=1))[:,None]
        prev=np.roll(normal,1,axis=0)
        move=(prev+normal)/np.maximum(.66,1+(prev*normal).sum(1))[:,None]
        shift[g]=np.clip(move,-1.45,1.45)*amount
        if g[-1]+1<len(xy) and np.array_equal(xy[g[0]],xy[g[-1]+1]):shift[g[-1]+1]=shift[g[0]]
    for factor in [1,.65,.35]:
        r=e.fit_bounds(replace(p,xy+shift*factor),e.box(p))
        if e.Face.loops(r)!=e.Face.loops(p) or crossings(r)!=crossings(p):continue
        if any(topology(mask(r,n))!=topology(mask(p,n)) for n in [200,500]):continue
        return r
    return p

def fit(p,b):
    # Adjust stroke thickness by reallocating space only between successive coordinates.
    xy,rings,_,tri,bands=features(p)
    out=xy.copy()
    edges=[(i,j) for g in rings for i,j in zip(g,g[1:]+g[:1]) if abs(xy[i,0]-xy[j,0])<.1 and abs(xy[i,1]-xy[j,1])>55]
    vertical=[]
    for (i,j),(k,l) in combinations(edges,2):
        u,v=sorted(xy[[i,j],1]);a,d=sorted(xy[[k,l],1])
        if min(v,d)-max(u,a)>45 and 30<=abs(xy[i,0]-xy[k,0])<=74 and (xy[i,1]-xy[j,1])*(xy[k,1]-xy[l,1])<0:
            vertical.append([i,j,k,l])
    for axis,protected in enumerate([vertical,bands]):
        levels=np.unique(xy[:,axis]);gaps=np.diff(levels)
        factor=size(b)[axis]/sum(gaps)
        keep=np.zeros(len(gaps))
        for group in tri+protected:
            u,v=xy[group,axis].min(),xy[group,axis].max()
            k=(levels[:-1]>=u)&(levels[1:]<=v)
            keep[k]=np.maximum(keep[k],1 if group in protected else .45)
        correction=keep*(1-factor)*(.66 if axis else .48)
        correction-=sum(correction*gaps)/sum(gaps)*(1-keep)/max(.1,1-sum(keep*gaps)/sum(gaps))
        new=gaps*np.clip(factor+correction,.67*factor,1.65*factor)
        out[:,axis]=np.interp(xy[:,axis],levels,np.r_[0,np.cumsum(new)])
    q=e.fit_bounds(replace(p,out),b)
    raw=e.fit_bounds(p,b)
    if e.Face.loops(q)!=e.Face.loops(p) or crossings(q)!=crossings(raw) or topology(mask(q,440))!=topology(mask(raw,440)):return raw
    return q

