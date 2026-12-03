"""Tiny server-side SVG charts (PB-31 to PB-33).

Charts are plain inline SVG, styled by classes in style.css, so they need no JavaScript
library, work in light and dark mode, and come with a data table for screen readers.
"""
import math
from datetime import date

from markupsafe import Markup, escape

W, H = 640, 260
LEFT, RIGHT, TOP, BOTTOM = 52, 16, 16, 34


def _nice_ticks(lo, hi, count=5):
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / (count - 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=raw)
    start = math.floor(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 0.5:
        ticks.append(round(v, 6))
        v += step
        if len(ticks) > 12:
            break
    return ticks


def _fmt(v):
    return f"{v:,.1f}".rstrip("0").rstrip(".")


def short_date(d):
    return f"{d:%b} {d.day}"


def _frame(ticks, y, x_labels, title_id, desc):
    parts = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-labelledby="{title_id}" '
             f'preserveAspectRatio="xMidYMid meet"><desc>{escape(desc)}</desc>']
    for t in ticks:
        yy = y(t)
        parts.append(f'<line class="grid" x1="{LEFT}" x2="{W - RIGHT}" y1="{yy:.1f}" y2="{yy:.1f}"/>'
                     f'<text class="axis" x="{LEFT - 8}" y="{yy + 4:.1f}" text-anchor="end">{_fmt(t)}</text>')
    for xx, label, anchor in x_labels:
        parts.append(f'<text class="axis" x="{xx:.1f}" y="{H - 10}" text-anchor="{anchor}">{escape(label)}</text>')
    return parts


def line_chart(series, unit, title_id, desc):
    """series: [{"points": [(date, value)], "cls": "line-a", "label": str, "dots": bool}]"""
    allpts = [p for s in series for p in s["points"]]
    if not allpts:
        return None
    dates = [p[0] for p in allpts]
    vals = [p[1] for p in allpts]
    d0, d1 = min(dates), max(dates)
    lo, hi = min(vals), max(vals)
    pad = max((hi - lo) * 0.15, 1)
    ticks = _nice_ticks(max(0, lo - pad) if lo >= 0 else lo - pad, hi + pad)
    tlo, thi = ticks[0], ticks[-1]
    span = (d1 - d0).days or 1

    def x(d):
        if d0 == d1:
            return (LEFT + W - RIGHT) / 2
        return LEFT + (d - d0).days / span * (W - LEFT - RIGHT)

    def y(v):
        return TOP + (thi - v) / (thi - tlo) * (H - TOP - BOTTOM)

    labels = [(x(d0), short_date(d0), "start")]
    if d1 != d0:
        if span >= 14:
            mid = date.fromordinal((d0.toordinal() + d1.toordinal()) // 2)
            labels.append((x(mid), short_date(mid), "middle"))
        labels.append((x(d1), short_date(d1), "end"))
    parts = _frame(ticks, y, labels, title_id, desc)
    for s in series:
        pts = sorted(s["points"])
        coords = " ".join(f"{x(d):.1f},{y(v):.1f}" for d, v in pts)
        if len(pts) > 1:
            parts.append(f'<polyline class="{s["cls"]}" points="{coords}"/>')
        if s.get("dots", True):
            for d, v in pts:
                parts.append(f'<circle class="{s["cls"]}-dot" cx="{x(d):.1f}" cy="{y(v):.1f}" r="4">'
                             f'<title>{short_date(d)}: {_fmt(v)} {unit}</title></circle>')
    parts.append("</svg>")
    return Markup("".join(parts))


def bar_chart(bars, unit, title_id, desc):
    """bars: [(week_start_date, value)] in order."""
    if not bars:
        return None
    hi = max(v for _, v in bars)
    ticks = _nice_ticks(0, hi if hi > 0 else 1)
    thi = ticks[-1]
    n = len(bars)
    slot = (W - LEFT - RIGHT) / n
    bw = max(3, min(48, slot * 0.7))

    def y(v):
        return TOP + (thi - v) / thi * (H - TOP - BOTTOM)

    every = max(1, math.ceil(n / 6))
    labels = [(LEFT + slot * i + slot / 2, short_date(d), "middle")
              for i, (d, _) in enumerate(bars) if i % every == 0 or i == n - 1]
    if len(labels) > 1 and labels[-1][0] - labels[-2][0] < 60:
        labels.pop(-2)
    parts = _frame(ticks, y, labels, title_id, desc)
    base = y(0)
    for i, (d, v) in enumerate(bars):
        cx = LEFT + slot * i + slot / 2
        top = y(v)
        parts.append(f'<rect class="bar" x="{cx - bw / 2:.1f}" y="{top:.1f}" width="{bw:.1f}" '
                     f'height="{max(0, base - top):.1f}" rx="3"><title>Week of {short_date(d)}: '
                     f'{_fmt(v)} {unit}</title></rect>')
    parts.append("</svg>")
    return Markup("".join(parts))
