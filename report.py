"""Build the published aggregate snapshot and its SVG, or render the SVG offline."""

import argparse
import json
import math
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from analysis import BASELINE, FOLLOWUP, ROOT, fetch_locked, summarize


def chart_svg(data):
    endpoints = data['endpoints']
    start, end = (endpoints[str(y)] for y in (BASELINE, FOLLOWUP))
    cohorts = [('all', 'All reports'), ('matched', 'Matched employers'), ('only', 'Only in that year')]
    paired = data['paired']['matched']
    counts = [paired[k] for k in ('closer_to_zero', 'same_distance', 'farther_from_zero')]
    n = paired['n']
    low, high = 0, 0
    for sample in (start, end):
        for key, _ in cohorts:
            value = sample[key]['median_gap_pct']
            if value is not None:
                low, high = min(low, Decimal(value)), max(high, Decimal(value))
    step = max(2, math.ceil((high - low) / 6))
    xmin, xmax = step * math.floor(low / step), step * max(1, math.ceil(high / step))

    def x(value):
        return 243 + 551 * (Decimal(value) - xmin) / (xmax - xmin)

    def text(tx, ty, label, *, size=16, fill='#263449', weight=400, anchor='start'):
        return (f'<text x="{tx}" y="{ty}" fill="{fill}" font-size="{size}" '
                f'font-weight="{weight}" text-anchor="{anchor}">{escape(label)}</text>')

    ink, muted, navy, teal = '#14213a', '#495a70', '#334ca2', '#006b60'
    markers = (navy, teal)
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 542" role="img" aria-labelledby="title desc">',
        '<title id="title">Reported hourly gender pay gaps, UK reporting service</title>',
        '<desc id="desc">Comparison of median employer gaps in 2017/18 and 2025/26, with the share of matched '
        'employers whose gaps moved closer to or farther from zero. An accessible table is in the README.</desc>',
        '<rect width="860" height="542" rx="16" fill="#f3f6fb"/>',
        '<g font-family="system-ui, Segoe UI, sans-serif">',
        text(27, 37, 'UK GENDER PAY GAP SERVICE  /  EMPLOYER REPORTS', size=12, fill=teal, weight=700),
        text(27, 73, 'Did the gap narrow for the same employers?', size=29, fill=ink, weight=700),
        text(28, 101, 'Median reported hourly gap (%)  |  Positive = lower median hourly pay for women', fill=muted),
        '<rect x="24" y="119" width="812" height="242" rx="10" fill="white"/>',
    ]
    for tick in range(xmin, xmax + 1, step):
        pos = f'{x(tick):.2f}'
        svg.append(f'<line x1="{pos}" x2="{pos}" y1="177" y2="328" stroke="#dbe3ee"/>')
        svg.append(text(pos, 348, f'{tick}%', size=12, fill=muted, anchor='middle'))
    for lx, label, color in zip((560, 688), ('2017/18', '2025/26'), markers):
        svg.append(f'<circle cx="{lx}" cy="143" r="5" fill="{color}"/>')
        svg.append(text(lx + 11, 148, label, size=13, fill=ink, weight=600))
    for (key, label), y in zip(cohorts, (195, 253, 311)):
        svg.append(text(45, y + 5, label, size=15, weight=600))
        points = [item[key]['median_gap_pct'] for item in (start, end)]
        if all(v is not None for v in points):
            svg.append(f'<line x1="{x(points[0]):.2f}" x2="{x(points[1]):.2f}" y1="{y-3}" y2="{y+3}" '
                       'stroke="#8c9ab4" stroke-width="2"/>')
        for value, dy, label_dy, color in zip(points, (-3, 3), (-12, 20), markers):
            if value is not None:
                pos = f'{x(value):.2f}'
                svg.append(f'<circle cx="{pos}" cy="{y+dy}" r="5" fill="{color}"/>')
                formatted = format(Decimal(value).quantize(Decimal('0.01')).normalize(), 'f')
                svg.append(text(pos, y + label_dy, f'{formatted}%', size=13, fill=color, weight=700,
                                anchor='middle'))
    svg.append('<rect x="24" y="379" width="812" height="127" rx="10" fill="white"/>')
    svg.append(text(45, 410, f'Movement toward or away from zero  |  {n:,} matched employers',
                    size=16, fill=ink, weight=700))
    if n:
        pos = Decimal(45)
        for count, label, color, lx in zip(counts, ('Closer', 'Same distance', 'Farther'),
                                           (teal, '#697a90', '#a44c1b'), (45, 307, 587)):
            share = Decimal(count) / n
            width = 766 * share
            svg.append(f'<rect x="{pos:.3f}" y="428" width="{width:.3f}" height="19" fill="{color}"/>')
            svg.append(f'<rect x="{lx}" y="467" width="10" height="10" rx="2" fill="{color}"/>')
            svg.append(text(lx + 17, 477, f'{label}: {share:.1%}', size=15, fill=ink, weight=600))
            pos += width
    else:
        svg.append(text(45, 450, 'No matched employers in this sample.', fill=muted))
    svg.append(text(28, 529, 'One report = one vote. The unmatched groups are different rosters.', size=12,
                    fill=muted))
    return '\n'.join([*svg, '</g>', '</svg>', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache-dir', type=Path, default=ROOT / '.cache')
    parser.add_argument('--out-dir', type=Path, default=ROOT / 'reports')
    parser.add_argument('--chart-only', action='store_true', help='Render using summary.json; no downloads.')
    args = parser.parse_args()
    summary_path = args.out_dir / 'summary.json'
    if args.chart_only:
        result = json.loads(summary_path.read_text(encoding='utf-8'))
    else:
        lock = json.loads((ROOT / 'data/source-lock.json').read_text(encoding='utf-8'))
        sources = {entry['year']: entry for entry in lock['years']}
        if set(sources) != {BASELINE, FOLLOWUP} or len(lock['years']) != 2:
            raise ValueError('Source lock does not contain the two reporting years')
        result = summarize(*(fetch_locked(sources[y], args.cache_dir / f'{y}.csv')
                             for y in (BASELINE, FOLLOWUP)))
        args.out_dir.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8', newline='\n')
    (args.out_dir / 'pay-gap.svg').write_text(chart_svg(result), encoding='utf-8', newline='\n')
    print(f"Wrote aggregate report for {result['paired']['matched']['n']:,} matched employers")


if __name__ == '__main__':
    main()
