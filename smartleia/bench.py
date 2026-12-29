"""Portable evidence from a SmartLEIA doctor run; no hardware access on comparison."""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import __version__


def report(checks, redact):
    if redact:
        checks = [dict(c) for c in checks]
        for c in checks:
            layer, detail = c['layer'], c['detail']
            if layer == 'usb':
                c['detail'] = {'interfaces': len(detail)}
            elif layer == 'mode' and isinstance(detail, dict):
                c['detail'] = {'mode': detail['mode'], 'serial': None, 'port': None}
            elif c['state'] == 'fail' or layer == 'pcsc' and c['state'] == 'ok':
                c['detail'] = 'withheld'
    # Wheels and source checkouts do not necessarily contain Git metadata.
    # Hash installed modules so two builds carrying the same version are distinguishable.
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob('*.py')):
        digest.update(path.name.encode() + b'\0' + hashlib.sha256(path.read_bytes()).digest())
    return dict(schema=1, kind='smartleia.bench', recorded_utc=datetime.now(timezone.utc).isoformat(),
                smartleia=__version__, build_sha256=digest.hexdigest(), transport='direct-usb',
                redacted=redact, ok=all(c['state'] != 'fail' for c in checks), checks=checks)


def save(path, data):
    with open(path, 'x', encoding='utf-8', opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        json.dump(data, f, indent=2)
        f.write('\n')


def load(path):
    with open(path, encoding='utf-8') as f:
        r = json.load(f)
    if not isinstance(r, dict) or r.get('kind') != 'smartleia.bench' or r.get('schema') != 1:
        raise ValueError('Not a supported SmartLEIA bench report: {}'.format(path))
    for key in ('smartleia', 'build_sha256', 'transport', 'recorded_utc'):
        if not isinstance(r.get(key), str) or not r[key]:
            raise ValueError('Missing report field: ' + key)
    if not isinstance(r.get('checks'), list) or not r['checks']:
        raise ValueError('No checks in report')
    layers = {}
    for c in r['checks']:
        if not isinstance(c, dict) or not isinstance(c.get('layer'), str) or c['layer'] in layers or c.get('state') not in ('ok','info','fail','skipped') or 'detail' not in c:
            raise ValueError('Invalid or duplicate check')
        layers[c['layer']] = c
    r['checks'] = layers
    return r


def compare_files(args):
    try:
        before, after = load(args.baseline), load(args.current)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    changes, notes = [], []
    for key in ('smartleia', 'build_sha256', 'transport'):
        if before[key] != after[key]:
            changes.append(key + ' changed')
    a, b = before['checks'], after['checks']
    for key in sorted(set(a) | set(b)):
        if key not in a or key not in b:
            changes.append(key + (' missing from current report' if key not in b else ' newly recorded'))
            continue
        x, y = a[key], b[key]
        if x['state'] != y['state']:
            changes.append('{}: {} -> {}'.format(key, x['state'], y['state']))
        elif key == 'mode' and y['state'] == 'ok':
            old, new = x['detail'], y['detail']
            if not isinstance(old, dict) or not isinstance(new, dict):
                print('Invalid reader identity', file=sys.stderr)
                return 2
            if not old.get('serial') or not new.get('serial'):
                changes.append('board identity cannot be verified')
            elif old['serial'] != new['serial']:
                changes.append('board changed')
            elif old.get('port') != new.get('port'):
                notes.append('same board, port changed')
            if old.get('mode') != new.get('mode'):
                changes.append('reader mode changed')
        elif key != 'usb' and y['state'] != 'skipped' and x['detail'] != y['detail']:
            changes.append(key + ' result changed')
    # Two equal failures are not a successful reproduction.
    for name, run in [('baseline', a), ('current', b)]:
        if any(c['state'] == 'fail' for c in run.values()) or run.get('mode', {}).get('state') != 'ok' or run.get('card', {}).get('state') != 'ok':
            changes.append(name + ' bench not confirmed healthy')
    result = dict(match=not changes, changes=changes, notes=notes)
    print(json.dumps(result) if args.json else '\n'.join((['MATCH' if not changes else 'NOT A MATCH'] + changes + notes)))
    return int(bool(changes))
