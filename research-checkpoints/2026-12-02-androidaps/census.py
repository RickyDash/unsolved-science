"""Resume the public AndroidAPS archive census without storing personal readings."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile


HERE = Path(__file__).resolve().parent
PROJECT = 'https://www.openhumans.org/api/public/project/396/datafiles/?limit=1000'


def get(url):
    result = subprocess.run(['curl', '-sSL', '--max-time', '30', '--max-filesize', '32000000',
                             '--write-out', '%{http_code}', url], capture_output=True)
    status = result.stdout[-3:]
    if result.returncode or status != b'200':
        raise RuntimeError(f'Public download paused (HTTP {status.decode(errors="replace")}, curl {result.returncode}). Rerun with the same cache.')
    return result.stdout[:-3]


def list_files():
    rows = []
    url = PROJECT
    while url:
        page = json.loads(get(url))
        rows.extend(page['results'])
        url = page['next']
    return {'count': page['count'], 'results': rows}


def source_family(s):
    v = s.upper()
    if 'DEXCOM' in v:
        return 'Dexcom'
    if 'LIBRE' in v or 'ABBOTT' in v:
        return 'Libre'
    if 'MEDTRUM' in v:
        return 'Medtrum'
    if v.startswith('MM_') or 'GUARDIAN' in v or 'MEDTRONIC' in v:
        return 'Medtronic'
    if 'SIBION' in v:
        return 'Sibionics'
    if 'EVERSENSE' in v:
        return 'Eversense'
    return None


def accumulate(cache, record):
    key = record['metadata']['md5'].lower()
    stored = cache / (key + '.json')
    if stored.exists():
        return json.loads(stored.read_text())
    data = get(record['download_url'])
    if hashlib.md5(data).hexdigest() != key:
        raise RuntimeError('The archive disagrees with the uploader MD5.')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [n for n in z.namelist() if n.split('/')[-1].lower() == 'glucosevalues.json']
        if len(names) != 1:
            raise RuntimeError('Expected one GlucoseValues.json member.')
        rows = json.loads(z.read(names[0]))
    sensors = set()
    for row in rows:
        t, value, sensor = row.get('timestamp'), row.get('value'), row.get('sourceSensor')
        if (row.get('isValid', True) and isinstance(t, int) and 946684800000 <= t < 2208988800000
                and isinstance(value, (int, float)) and 40 <= value <= 400 and isinstance(sensor, str)):
            sensors.add(sensor)
    info = {'sha256': hashlib.sha256(data).hexdigest(), 'sources': sorted(sensors)}
    staged = stored.with_suffix('.tmp')
    staged.write_text(json.dumps(info))
    staged.replace(stored)
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True, help='Directory for file digests and source enums only.')
    parser.add_argument('--selection', choices=('checked', 'pending', 'all'), default='all')
    parser.add_argument('--catalog', type=Path, help='Previously downloaded public catalog envelope with count and results, for offline validation.')
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    snapshot = json.loads((HERE / 'checkpoint.json').read_text())
    checked = set(snapshot['checked_uploader_md5'])
    pending = set(snapshot['pending_uploader_md5_observed'])
    page = json.loads(args.catalog.read_text()) if args.catalog else list_files()
    listed = list({r['id']: r for r in page['results']}.values())
    glucose = [r for r in listed if 'GlucoseValues' in r['metadata'].get('tags', ())]
    keys = {r['metadata']['md5'].lower() for r in glucose}
    if args.selection == 'all':
        if len(listed) != page['count']:
            raise SystemExit('The public API returned fewer distinct file IDs than its count. Full-project coverage is unverified. The checked and pending selections refer to the frozen observed list.')
        selected = glucose
    else:
        wanted = checked if args.selection == 'checked' else pending
        if not wanted <= keys:
            raise SystemExit(f'This listing omits {len(wanted-keys)} requested archive digests. Keep the checkpoint pending.')
        selected = [r for r in glucose if r['metadata']['md5'].lower() in wanted]
    unique = {r['metadata']['md5'].lower(): r for r in selected}
    all_keys = list(unique)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for start in range(0, len(all_keys), 3):
            list(pool.map(lambda k: accumulate(args.cache, unique[k]), all_keys[start:start+3]))
    donors, sources, actual = defaultdict(set), set(), set()
    for r in selected:
        info = accumulate(args.cache, r)
        actual.add(info['sha256'])
        sources.update(info['sources'])
        donors[r['user']['id']].update(filter(None, map(source_family, info['sources'])))
    result = {'listed_files_processed': len(selected), 'distinct_archives': len(actual),
              'source_enum_values': sorted(sources),
              'family_sets_per_donor': dict(Counter(' + '.join(sorted(x)) or 'unidentified' for x in donors.values())),
              'sha256_of_sorted_archive_sha256s': hashlib.sha256(('\n'.join(sorted(actual))+'\n').encode()).hexdigest()}
    print(json.dumps(result, indent=2, sort_keys=True))
    if args.selection == 'checked' and result != snapshot['observed']:
        raise SystemExit('The checked subset differs from the recorded outcome.')


if __name__ == '__main__':
    main()
