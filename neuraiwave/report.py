"""A printable page to take to a doctor. One self-contained HTML file."""
import datetime as dt
from html import escape

from .features import FEATURES
from . import quicktest, trial
from .patterns import EVERYDAY, LEVEL_TEXT, PATTERNS


def _chart(points, usual, scale):
    vals = [v for _, v in points]
    lo = min(vals + [usual - 2 * scale])
    hi = max(vals + [usual + 2 * scale])
    span = (hi - lo) or 1
    y = lambda v: 8 + 64 * (1 - (v - lo) / span)
    x = lambda i: 6 + 428 * i / max(len(points) - 1, 1)
    path = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(points))
    return (f'<svg viewBox="0 0 440 80" role="img"><rect x="6" width="428" y="{y(usual + scale):.1f}" '
            f'height="{y(usual - scale) - y(usual + scale):.1f}" fill="#efefef"/>'
            f'<polyline points="{path}" fill="none" stroke="#257de0" stroke-width="2"/></svg>')


def build(trend, series, notes, alerts, demo=False, taps=(), typings=(), work=None, breaks=None):
    title, step = LEVEL_TEXT[trend["level"]]
    rows = ""
    for f, item in trend["features"].items():
        if "now" not in item:
            continue
        label, unit, _ = FEATURES[f]
        digits = 2 if f in ("rhythm", "asym") else 1
        pts = series.get(f, [])
        rows += (f"<tr><td>{escape(label)}<br><small>{escape(unit)}</small></td>"
                 f"<td>{item['usual']:.{digits}f}</td><td>{item['now']:.{digits}f}</td>"
                 f"<td>{item['z']:+.1f}</td><td>{_chart(pts, item['usual'], item['scale']) if pts else ''}</td></tr>")
    pats = "".join(
        f"<li><b>{escape(PATTERNS[p['id']]['name'])}</b>: {p['score']} out of 100 match. "
        f"{escape(PATTERNS[p['id']]['evidence'])}.</li>" for p in trend["patterns"])
    day = lambda t: dt.datetime.fromtimestamp(t).strftime("%d %b %Y %H:%M")
    note_html = "".join(f"<li>{day(n['t'])}: {escape(n['text'])}</li>" for n in notes) or "<li>None</li>"
    alert_html = "".join(f"<li>{day(a['t'])}: {escape(a['answer'] or 'not answered')}"
                         f"{' (' + escape(', '.join(a.get('signs', []))) + ')' if a.get('signs') else ''}</li>"
                         for a in alerts) or "<li>None</li>"
    tap_html = "".join(f"<tr><td>{day(r['t'])}</td><td>{int(r['left'][0])}</td><td>{int(r['right'][0])}</td></tr>"
                       for r in taps)
    if tap_html:
        tap_html = ("<h2>Finger tap test</h2><p>Alternating taps on two keys in 10 seconds.</p>"
                    f"<table><tr><th>Date</th><th>Left hand</th><th>Right hand</th></tr>{tap_html}</table>")
    type_html = "".join(f"<tr><td>{day(r['t'])}</td><td>{r['hold']:.0f} ms</td><td>{r['fix']:.1f}%</td>"
                        f"<td>{r['wpm']:.0f}</td></tr>" for r in typings)
    if type_html:
        type_html = ("<h2>Quick typing test</h2><p class=d><b>May not be accurate.</b> One minute of copying text, compared "
                     "with other people (Dhakal et al. 2018, mean age 24), not with this person's own baseline. "
                     "Not validated on patients.</p><table><tr><th>Date</th><th>Key hold time</th><th>Corrections</th>"
                     f"<th>Words per minute</th></tr>{type_html}<tr><td>Most people</td><td>{quicktest.HOLD[0]} to "
                     f"{quicktest.HOLD[1]} ms</td><td>up to {quicktest.FIX_MAX:.0f}%</td>"
                     f"<td>{quicktest.SPEED[0]} to {quicktest.SPEED[1]}</td></tr></table>")
    work_html = ""
    if work and work["judged"]:
        found = "".join(f"<li><b>{escape(f['name'])}</b> ({f['level']} signs): {escape('; '.join(f['why']))}</li>"
                        for f in work["judged"]["found"]) or "<li>Nothing stood out</li>"
        facts = "".join(f"<li>{escape(t)}</li>" for t in work["judged"]["measured"])
        work_html = (f"<h2>Work strain check, {day(work['last'])}</h2><p class=d><b>May not be accurate.</b> Self-reported "
                     "symptoms with simple rules. Not a validated questionnaire.</p>"
                     f"<p><b>{escape(work['judged']['title'])}.</b></p><ul>{found}{facts}</ul>")
    if breaks:
        work_html += (f"<h2>Break experiment</h2><p class=d><b>One person, not blinded.</b> {trial.DAYS} days, break reminders "
                      "on a random half of them, self-rated discomfort as the main outcome.</p>"
                      f"<p><b>{escape(breaks['title'])}.</b> {escape(breaks['text'])} {escape(breaks['followed'])}</p>")
    banner = "<p class=d><b>Demo data. This is an invented person.</b></p>" if demo else ""
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>NeurAiWave report</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;max-width:820px;margin:32px auto;padding:0 16px;color:#191919}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:6px;text-align:left}}
svg{{width:260px;height:48px}}.d{{border:1px solid #999;padding:8px 12px}}small{{color:#666}}</style>
<h1>Typing change report</h1>{banner}
<p>Made by NeurAiWave on {day(dt.datetime.now().timestamp())}.</p>
<p class="d"><b>For the clinician:</b> this is a self-monitoring summary, not a diagnosis. It compares
a person's typing with their own first {trend['ref_days']} typing days. The thresholds are not clinically validated.</p>
<h2>{escape(title)}</h2><p>{escape(step)}</p>
<h2>Measurements</h2><table><tr><th>Measure</th><th>Usual</th><th>Last 14 days</th>
<th>Change, in usual day-to-day spreads</th><th>Daily values (gray: usual range)</th></tr>{rows or '<tr><td colspan=5>Not enough data yet.</td></tr>'}</table>
<h2>Resemblance to research patterns</h2><p>The score shows how closely the change resembles a pattern. It is not
a chance of disease, and the patterns overlap.</p><ul>{pats or '<li>Not enough data yet.</li>'}</ul>
<p>Everyday causes to consider: {escape(', '.join(EVERYDAY))}.</p>
{work_html}{type_html}{tap_html}<h2>Notes from the person</h2><ul>{note_html}</ul><h2>Sudden-change checks</h2><ul>{alert_html}</ul></html>"""
