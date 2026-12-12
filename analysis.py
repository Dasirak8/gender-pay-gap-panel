"""Rebuild the case study from two pinned public reporting years."""

import csv
import hashlib
import io
import json
import re
import sqlite3
import tempfile
import time
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
SCALE = 10**9
MAX_BYTES = 12_000_000
SIZE_BANDS = ('Less than 250', '250 to 499', '500 to 999', '1,000 to 4,999',
              '5,000 to 19,999', '20,000 or more', 'Not Provided')
COLUMNS = ('EmployerId', 'DiffMedianHourlyPercent', 'EmployerSize')


def parse(payload):
    """Retain only publisher ID, gap in billionths of a percent, and size band."""
    stream = csv.DictReader(io.StringIO(payload.decode('utf-8-sig'), newline=''), strict=True)
    fields = stream.fieldnames or []
    if len(fields) != len(set(fields)) or not set(COLUMNS).issubset(fields):
        raise ValueError('Unexpected source columns')
    rows = {}
    for record in stream:
        key, gap, size = (record[field] for field in COLUMNS)
        if None in record or None in record.values():
            raise ValueError(f'Malformed row near CSV line {stream.line_num}')
        if not re.fullmatch(r'[0-9]{1,12}', key) or not 0 < int(key):
            raise ValueError(f'Invalid employer key near CSV line {stream.line_num}')
        key = int(key)
        if key in rows:
            raise ValueError(f'Duplicate employer key near CSV line {stream.line_num}')
        if (not re.fullmatch(r'[+-]?[0-9]{1,6}(?:\.[0-9]{1,9})?', gap)
                or size not in SIZE_BANDS):
            raise ValueError(f'Invalid gap or size near CSV line {stream.line_num}')
        rows[key] = (key, int(Decimal(gap) * SCALE), size)
    if not rows:
        raise ValueError('Empty source data')
    return sorted(rows.values())


def scoped_sha(rows):
    canonical = json.dumps(rows, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    return hashlib.sha256(canonical).hexdigest()


def fetch_locked(lock, target):
    """Verify the source slice before installing its CSV in the local-only cache."""
    present = target.exists()
    if present:
        with target.open('rb') as handle:
            payload = handle.read(MAX_BYTES + 1)
    else:
        request = Request(lock['url'], headers={'User-Agent': 'gender-pay-gap-panel/1.0',
                                                'Accept': 'text/csv, application/octet-stream'})
        for attempt in range(3):
            try:
                with urlopen(request, timeout=30) as response:
                    payload = response.read(MAX_BYTES + 1)
                break
            except HTTPError as error:
                if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise
            except (URLError, TimeoutError):
                if attempt == 2:
                    raise
            time.sleep(2**attempt)
    if len(payload) > MAX_BYTES:
        raise ValueError(f'Source exceeds byte limit: {target.name}')
    rows = parse(payload)
    if len(rows) != lock['rows'] or scoped_sha(rows) != lock['scoped_sha256']:
        raise ValueError(f'Source drift: {target.name} does not match the pinned slice')
    if not present:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
            path = Path(handle.name)
            try:
                handle.write(payload)
                handle.close()
                path.replace(target)
            finally:
                path.unlink(missing_ok=True)
    return rows


BASELINE, FOLLOWUP = 2017, 2025
PAIR_COUNTS = ('lower_signed', 'same_signed', 'higher_signed', 'closer_to_zero',
               'same_distance', 'farther_from_zero', 'baseline_positive', 'positive_to_nonpositive')


def summarize(baseline, followup):
    """Run the endpoint and paired queries against a private in-memory database."""
    def decimal_text(twice):
        return format((Decimal(twice) / (2 * SCALE)).normalize(), 'f')

    def blank_pair():
        return dict(n=0, median_change_pp=None, median_abs_change_pp=None,
                    **dict.fromkeys(PAIR_COUNTS, 0))

    endpoints = {str(year): {cohort: {'n': 0, 'median_gap_pct': None}
                            for cohort in ('all', 'matched', 'only')}
                 for year in (BASELINE, FOLLOWUP)}
    paired = {'matched': blank_pair(), 'screened': blank_pair(),
              'by_baseline_size': {size: blank_pair() for size in SIZE_BANDS}}
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    try:
        db.execute('CREATE TABLE reports (year INTEGER, employer_id INTEGER, gap INTEGER NOT NULL, '
                   'size TEXT NOT NULL, PRIMARY KEY (year, employer_id)) WITHOUT ROWID')
        db.executemany('INSERT INTO reports VALUES (?, ?, ?, ?)',
                       ((year, *row) for year, rows in ((BASELINE, baseline), (FOLLOWUP, followup))
                        for row in rows))
        for row in db.execute((ROOT / 'sql/coverage.sql').read_text(encoding='utf-8')):
            endpoints[str(row['year'])][row['cohort']] = {
                'n': row['n'], 'median_gap_pct': decimal_text(row['median_twice'])}
        params = {'baseline': BASELINE, 'followup': FOLLOWUP}
        for row in db.execute((ROOT / 'sql/paired.sql').read_text(encoding='utf-8'), params):
            bucket = row['bucket']
            metrics = {'n': row['n'], 'median_change_pp': decimal_text(row['signed_twice']),
                       'median_abs_change_pp': decimal_text(row['abs_twice']),
                       **{name: row[name] for name in PAIR_COUNTS}}
            if bucket.startswith('band:'):
                paired['by_baseline_size'][bucket[5:]] = metrics
            else:
                paired[bucket] = metrics
    finally:
        db.close()

    matched = paired['matched']
    if any(data['all']['n'] != data['matched']['n'] + data['only']['n']
           or data['matched']['n'] != matched['n'] for data in endpoints.values()):
        raise ValueError('Endpoint rosters do not reconcile')
    groups = paired['by_baseline_size']
    if (any(sum(group[field] for group in groups.values()) != matched[field]
            for field in ('n', *PAIR_COUNTS)) or paired['screened']['n'] > matched['n']):
        raise ValueError('Matched scopes do not reconcile')
    for group in (matched, paired['screened'], *groups.values()):
        for names in (PAIR_COUNTS[:3], PAIR_COUNTS[3:6]):
            if sum(group[name] for name in names) != group['n']:
                raise ValueError('Paired direction counts do not reconcile')
    return {'endpoints': endpoints, 'paired': paired}
