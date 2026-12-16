"""Match a set of complete local SimSun contours with a Bai IDS position."""
from contextlib import closing
from functools import lru_cache
import json,sqlite3
import numpy as np
from core import D,e
from core import checked
from parts32 import crowns

@lru_cache(1)
def partitions():
    out=json.loads((D/'pairs.json').read_text('utf8'))
    for c,s,_,index,_,scores,_ in json.loads((D/'corpus21/pool.json').read_text('utf8')):
        if min(scores)>=.75:out[c]=(s,index)
    out.update(checked)
    for c in ('𩫉','𱅽'):out.pop(c,None)
    for c,head in crowns.items():
        if c in out and out[c][0].endswith('高'):
            top,base=out[c][1]
            out[c]=(out[c][0],[sorted(set(top)-set(head)),sorted(set(base)|set(head))])
    return out

@lru_cache(256)
def bai(c):
    row=[lookup().get(c)]
    return [s.split('(')[0] for field in row[0].split('\t') for s in field.split(';')] if row and row[0] else []

@lru_cache(1)
def lookup():return json.loads((D/'bai.json').read_text('utf8'))

def pieces(font,c,groups):
    # Pick numbers index islands with their holes. Library numbers index
    # individual contours, including holes. Never compare the two directly.
    if c=='釒':
        return [('丿',{0})]
    if c not in partitions():return []
    s,idx=partitions()[c]
    alt=s.replace('釒','金').replace('訁','言').replace('氵','水').replace('扌','手').replace('亻','人')
    if not {s,alt}.intersection(bai(c)):return []
    rings=font.contours(c)[0]
    if sorted(sum(idx,[]))!=list(range(len(rings))):return []
    result=[]
    for name,ids in zip(s[1:],idx):
        selected=[rings[i][1].value for i in ids]
        cells={i for i,p in enumerate(groups) if any(p.value[:len(q)]==q for q in selected)}
        if not cells or sum(len(groups[i].value) for i in cells)!=sum(map(len,selected)):return []
        result.append((name,cells))
    if sorted(i for _,part in result for i in part)!=list(range(len(groups))):return []
    return result

def identify(font,c,groups,pick):
    chosen=set(pick)
    if chosen==set(range(len(groups))):return c
    for name,part in pieces(font,c,groups):
        if part==chosen:return name
        # In 鉤 the short detached stroke at lower right is a small 丿.
        if c=='鉤' and name=='釒' and part=={2,3,4,5} and chosen=={2,3,4}:return '㇯釒丿'
    return ''

def subtract(font,c,groups,remove):
    if '⿸丅丶' in bai(c) and c=='下' and remove=='丶':
        # 下 has a joined dot, not a detachable island.
        return font.outline('丅')[0],'依白式分解取「丅」'
    matches=[part for name,part in pieces(font,c,groups) if name==remove]
    if len(matches)!=1:
        raise ValueError('無法唯一確定要減的部件。請改用圈取，直接保留需要的輪廓。')
    return e.combine(p for i,p in enumerate(groups) if i not in matches[0]),f'從「{c}」移除「{remove}」'
