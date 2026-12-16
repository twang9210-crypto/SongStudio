"""Local TrueType outlines and IDS composition, in a 1000-unit design square."""
import io
import json
import os
import re
import sys
from collections import defaultdict
from functools import lru_cache
from statistics import median
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont, ImageChops
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

FONTDIR = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
FONTS = {"宋體": ["simsun.ttc", "simsunb.ttf", "SimsunExtG.ttf"],
         "黑體": ["simhei.ttf"], "仿宋": ["simfang.ttf"], "楷體": ["simkai.ttf"]}
OPENINGS = {'⿴': (0.2, 0.2, 0.6, 0.6), '⿵': (0.16, 0.07, 0.68, 0.69), '⿶': (0.17, 0.22, 0.66, 0.71), '\u2ffc': (0.05, 0.19, 0.72, 0.62), '\u2ffd': (0.04, 0.29, 0.62, 0.63), '⿷': (0.23, 0.19, 0.72, 0.62), '⿸': (0.27, 0.05, 0.68, 0.69), '⿹': (0.05, 0.07, 0.69, 0.68), '⿺': (0.34, 0.29, 0.62, 0.63), '⿻': (0.05, 0.05, 0.9, 0.9)}
def transform(rec, sx=1, sy=1, dx=0, dy=0):
    out = RecordingPen()
    rec.replay(TransformPen(out, (sx, 0, 0, sy, dx, dy)))
    return out

def box(rec):
    pen = BoundsPen(None)
    rec.replay(pen)
    return pen.bounds

def combine(records):
    pen = RecordingPen()
    for rec in records:
        rec.replay(pen)
    return pen

class Face:
    def __init__(self, style):
        self.style = style
        self.parts_file = Path(__file__).with_name("parts.json")
        self.parts = self.read_parts()
        self.faces = []
        for name in FONTS[style]:
            path = FONTDIR / name
            if path.is_file():
                font = TTFont(path, fontNumber=0, lazy=True)
                self.faces.append((name, font, font.getBestCmap(), font.getGlyphSet()))
    @lru_cache(maxsize=2048)
    def outline(self, char):
        for name, font, cmap, glyphs in self.faces:
            gn = cmap.get(ord(char))
            if not gn:
                continue
            raw = DecomposingRecordingPen(glyphs)
            glyphs[gn].draw(raw)
            k = 1000 / font["head"].unitsPerEm
            rec = transform(raw, k, k, 0, 1000-font["hhea"].ascent*k)
            if box(rec):
                return rec, name
        raise ValueError("所選書體缺少字形：" + char)
    def read_parts(self):
        if self.parts_file.is_file():
            return json.loads(self.parts_file.read_text(encoding="utf-8"))
        return {}

    @lru_cache(maxsize=2048)
    def contours(self,char):
        rec, name = self.outline(char)
        contours, current = [], RecordingPen()
        for command in rec.value:
            current.value.append(command)
            if command[0] in ("closePath", "endPath"):
                contours.append((box(current), current))
                current = RecordingPen()
        return contours,name

    @staticmethod
    def loops(rec):
        # TrueType contour winding distinguishes filled islands from counters.
        areas = []
        pen = AreaPen(None)
        for cmd,args in rec.value:
            getattr(pen,cmd)(*args)
            if cmd=="closePath":
                areas.append(pen.value)
                pen.value = 0
        return sum(a>0 for a in areas),sum(a<0 for a in areas)

def fit_bounds(rec,target,blend=1):
    b = box(rec)
    x,y,u,v = [a+blend*(t-a) for a,t in zip(b,target)]
    return transform(rec,(u-x)/(b[2]-b[0]),(v-y)/(b[3]-b[1]),
                     x-b[0]*(u-x)/(b[2]-b[0]),y-b[1]*(v-y)/(b[3]-b[1]))
def image(rec, size, pad=0):
    # FreeType rasterizes the same quadratic outlines that the SVG exporter uses.
    pen = TTGlyphPen(None)
    rec.replay(pen)
    fb = FontBuilder(1000,isTTF=True)
    fb.setupGlyphOrder([".notdef","sample"])
    fb.setupCharacterMap({0xe000:"sample"})
    fb.setupGlyf({".notdef":TTGlyphPen(None).glyph(),"sample":pen.glyph()})
    bounds = box(rec)
    fb.setupHorizontalMetrics({".notdef":(1000,0),"sample":(1000,round(bounds[0]))})
    fb.setupHorizontalHeader(ascent=1000,descent=0)
    fb.setupNameTable({"familyName":"Preview","styleName":"Regular"})
    fb.setupOS2(sTypoAscender=1000,sTypoDescender=0,usWinAscent=1000,usWinDescent=0)
    fb.setupPost()
    buf = io.BytesIO()
    fb.save(buf)
    mask = Image.new("L",(size+2*pad,size))
    font = ImageFont.truetype(io.BytesIO(buf.getvalue()),size)
    ImageDraw.Draw(mask).text((pad,size),"\ue000",font=font,fill=255,anchor="ls",stroke_width=0)
    result = Image.new("RGBA",mask.size)
    result.putalpha(mask)
    return result
