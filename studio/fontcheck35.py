"""Match fonts without packaging any Windows font file or contour data."""
from pathlib import Path
import hashlib, json
from functools import lru_cache

HERE=Path(__file__).resolve().parent

def signature(face,glyph):
    table=face['glyf']
    points,ends,flags=table[glyph].getCoordinates(table)
    # Outline, off-curve flags, winding/order and the metrics used by engine.Face.
    raw=(face['head'].unitsPerEm,face['hhea'].ascent,list(points),list(ends),list(flags))
    return hashlib.sha256(repr(raw).encode('ascii')).digest()[:16]

def reference(engine,font,folder):
    files={}
    hashes={}
    for name,face,cmap,_ in font.faces:
        files[name]=[face['name'].getDebugName(5),hashlib.sha256((engine.FONTDIR/name).read_bytes()).hexdigest()]
        for n,g in cmap.items():
            if n not in hashes:hashes[n]=signature(face,g)
    (folder/'versions.json').write_text(json.dumps(files,indent=2),'utf8')
    (folder/'glyphs.bin').write_bytes(b''.join(n.to_bytes(4,'little')+v for n,v in hashes.items()))

def check(engine,font):
    files=json.loads((HERE/'versions.json').read_text('utf8'))
    available={n:f for n,f,_,_ in font.faces}
    issues=[]
    for name,(v,sha) in files.items():
        if name not in available:state='未安裝'
        elif hashlib.sha256((engine.FONTDIR/name).read_bytes()).hexdigest()==sha:state='一致'
        else:state='版本不同，將逐字校驗'
        print('  ',name,v,state)
        if state!='一致':issues.append(name+' '+state)
    if not issues:
        font.compatible=lambda c: True
        return issues
    raw=(HERE/'glyphs.bin').read_bytes()
    hashes={int.from_bytes(raw[j:j+4],'little'):raw[j+4:j+20] for j in range(0,len(raw),20)}
    @lru_cache(maxsize=4096)
    def compatible(c):
        for _,face,cmap,_ in font.faces:
            if ord(c) in cmap:
                return hashes.get(ord(c))==signature(face,cmap[ord(c)])
        return False
    font.compatible=compatible
    original=font.outline
    def guarded(c):
        if not compatible(c):raise ValueError('本機宋體缺字或輪廓與基準不符，無法安全取件：「'+c+'」。請核對 Windows 宋體版本。')
        return original(c)
    font.outline=guarded
    return issues
