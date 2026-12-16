"""Non-grid compositions. Coordinates are in the editor's 1000-unit em."""
from fontTools.pens.reverseContourPen import ReverseContourPen
from core import points,replace
from round22 import e,shape_ok,resize_part
from parts32 import options

def turn(p,op):
    if op=='⿿':return e.transform(p,-1,-1,1000,1000)
    # A reflection reverses winding. Restore it before merging filled paths.
    q=e.RecordingPen()
    e.transform(p,-1,1,1000,0).replay(ReverseContourPen(q))
    return q

def open_ge(p):
    # Existing SimSun 戈. Move the crossing and the body left together,
    # then let the long hook run below the inset, without shortening the bar.
    a=points(p)
    if len(a)!=58:raise ValueError('戈的輪廓版本不同，請用圈件自由疊放')
    a[:10]+=[38,45]
    a[10:21]=[(875,82),(899,244),(913,244),(907,140),(912,96),(944,69),
              (954,60),(953,51),(952,40),(917,32),(886,32)]
    a[21:31]=[(720,32),(441,78),(331,236),(218,121),(73,58),
              (65,73),(208,159),(308,277),(264,400),(250,653)]
    a[31:36]=[(129,639),(89,634),(76,614),(39,651),(248,677)]
    a[36:42]=[(244,846),(239,969),(334,928),(299,905),(297,799),(300,683)]
    a[42:46]=[(808,741),(853,791),(926,731),(301,659)]
    a[46:55]=[(309,454),(348,328),(425,432),(462,545),(461,595),
              (553,557),(519,540),(448,382),(365,286)]
    a[55:58]=[(452,130),(655,75),(875,82)]
    q=replace(p,a)
    if not shape_ok(p,q):raise ValueError('戈的交筆請核對')
    return q

def preset(font,s,groups):
    if s=='⿻戈巾':
        scarf=font.outline('巾')[0]
        q,_=resize_part(scarf,list(e.box(scarf)),[565,139,902,685])
        return [open_ge(font.outline('戈')[0]),q],[1,1],'戈的交筆左移，巾置於右側。兩件可分開拖動。'
    if s=='⿲丨⿱口氺丨' and font.compatible('𭇫'):
        bar=font.outline('丨')[0]
        mouth=next(p for h,p,_ in options(font,'⿱1口','') if h=='𭇫')
        water=font.outline('氺')[0]
        q,_=resize_part(water,list(e.box(water)),[235,38,765,562])
        r,_=resize_part(mouth,list(e.box(mouth)),[212,575,791,933])
        return [e.transform(bar,dx=-407),r,q,e.transform(bar,dx=376)],[1,2,1],'口取自𭇫。兩豎、口及氺可分開拖動。'
