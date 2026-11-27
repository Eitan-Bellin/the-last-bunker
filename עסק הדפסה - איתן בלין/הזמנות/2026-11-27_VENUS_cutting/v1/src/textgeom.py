"""Text -> shapely polygons (mm) from a TTF/WOFF via fontTools; cap height scaled to `cap_mm`."""
import numpy as np
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

class FlatPen(BasePen):
    def __init__(self, gs, steps=12):
        super().__init__(gs); self.contours = []; self.cur = []; self.steps = steps
    def _moveTo(self, p): self.cur = [p]
    def _lineTo(self, p): self.cur.append(p)
    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for t in np.linspace(0, 1, self.steps)[1:]:
            a = (1-t)**3; b = 3*(1-t)**2*t; c = 3*(1-t)*t**2; d = t**3
            self.cur.append((a*p0[0]+b*p1[0]+c*p2[0]+d*p3[0], a*p0[1]+b*p1[1]+c*p2[1]+d*p3[1]))
    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for t in np.linspace(0, 1, self.steps)[1:]:
            self.cur.append(((1-t)**2*p0[0]+2*(1-t)*t*p1[0]+t*t*p2[0], (1-t)**2*p0[1]+2*(1-t)*t*p1[1]+t*t*p2[1]))
    def _closePath(self):
        if len(self.cur) > 2: self.contours.append(self.cur)
        self.cur = []
    _endPath = _closePath

def text_polys(fontfile, text, cap_mm, tracking=0.06):
    f = TTFont(fontfile); gs = f.getGlyphSet(); cmap = f.getBestCmap()
    capH = f['OS/2'].sCapHeight if hasattr(f['OS/2'], 'sCapHeight') and f['OS/2'].sCapHeight else f['head'].unitsPerEm * 0.7
    s = cap_mm / capH
    x = 0; out = []
    for ch in text:
        gn = cmap[ord(ch)]; g = gs[gn]; pen = FlatPen(gs); g.draw(pen)
        rings = [Polygon([(x + px * s, py * s) for px, py in c]).buffer(0) for c in pen.contours]
        # even-odd: sort by area, xor
        geom = None
        for r in sorted(rings, key=lambda r: -r.area):
            geom = r if geom is None else geom.symmetric_difference(r)
        if geom is not None: out.append(geom)
        x += g.width * s + tracking * cap_mm
    u = unary_union(out)
    minx, miny, maxx, maxy = u.bounds
    from shapely.affinity import translate, scale
    k = cap_mm / (maxy - miny)          # exact letter height = cap_mm
    u = scale(translate(u, -(minx + maxx) / 2, -(miny + maxy) / 2), k, k, origin=(0, 0))
    return u, ((maxx - minx) * k, (maxy - miny) * k)

def min_stroke(geom, probe=(0.6, 0.7, 0.8, 0.9, 1.0)):
    """smallest stroke width: area lost by an opening (erode+dilate) of width w"""
    res = {}
    for w in probe:
        o = geom.buffer(-w / 2).buffer(w / 2)
        res[w] = round(1 - o.area / geom.area, 3)
    return res
