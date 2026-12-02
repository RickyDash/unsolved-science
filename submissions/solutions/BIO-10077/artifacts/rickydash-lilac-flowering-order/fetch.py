"""Download and canonicalize USA-NPN's dated observations of lilac phase 205."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


SERVICE = 'https://services.usanpn.org/npn_portal/observations/getObservations.json'
COLUMNS = ('observation_id', 'site_id', 'individual_id', 'observation_date',
           'phenophase_status', 'dataset_id')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fetch_year(year, archive_dir):
    params = {'start_date': f'{year}-01-01', 'end_date': f'{year}-07-31',
              'species_id[1]': '35', 'phenophase_id[1]': '205',
              'additional_field[1]': 'Dataset_ID', 'climate_data': '0',
              'request_src': 'Unsolved Science field ecology'}
    url = SERVICE + '?' + urlencode(params)
    req = Request(url, headers={'User-Agent': 'Field-ecology-archive/1.0'})
    with urlopen(req, timeout=75) as response:
        raw = response.read()
    rows = json.loads(raw)
    if not isinstance(rows, list) or not rows:
        raise ValueError(f'{year}: empty or unexpected USA-NPN response')
    projected = []
    for row in rows:
        if (row['species_id'], row['phenophase_id']) != (35, 205):
            raise ValueError(f'{year}: source returned another species or phenophase')
        if not params['start_date'] <= row['observation_date'] <= params['end_date']:
            raise ValueError(f'{year}: observation outside request window')
        projected.append(tuple(row[column] for column in COLUMNS))
    if archive_dir is not None:
        (archive_dir / f'{year}.json.gz').write_bytes(gzip.compress(raw, mtime=0))
    record = {'year': year, 'url': url, 'raw_bytes': len(raw),
              'raw_sha256': digest(raw), 'observations': len(rows)}
    return projected, record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outdir', type=Path)
    parser.add_argument('--raw-dir', type=Path,
                        help='Optionally retain unprojected public annual responses locally')
    parser.add_argument('--expect', type=Path, help='Compare with an earlier source manifest')
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    if args.raw_dir:
        args.raw_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda y: fetch_year(y, args.raw_dir), range(2015, 2026)))
    all_rows = sorted((row for rows, _ in results for row in rows), key=lambda row: row[0])
    ids = {row[0] for row in all_rows}
    if len(ids) != len(all_rows):
        raise ValueError('Repeated observation ID in the annual extracts')
    buf = io.StringIO(newline='')
    writer = csv.writer(buf, lineterminator='\n')
    writer.writerow(COLUMNS)
    writer.writerows(all_rows)
    canonical = buf.getvalue().encode('utf-8')
    source_record = {'publisher': 'USA National Phenology Network',
                     'dataset': 'Plant and Animal Phenology Data, Status and Intensity',
                     'doi': 'https://doi.org/10.5066/F78S4N1V',
                     'terms': 'https://www.usanpn.org/about/terms',
                     'license': 'https://creativecommons.org/licenses/by/4.0/',
                     'retrieved_utc': datetime.now(timezone.utc).isoformat(),
                     'columns': COLUMNS, 'rows': len(all_rows),
                     'csv_sha256': digest(canonical), 'requests': [item for _, item in results]}
    if args.expect:
        expected = json.loads(args.expect.read_text())
        if source_record['csv_sha256'] != expected['csv_sha256']:
            raise ValueError('The current API projection differs from the pinned observation snapshot')
    (args.outdir / 'observations.csv.gz').write_bytes(gzip.compress(canonical, mtime=0))
    (args.outdir / 'sources.json').write_text(json.dumps(source_record, indent=2) + '\n')
    print(f"{len(all_rows)} distinct observations; canonical SHA-256 {digest(canonical)}")


if __name__ == '__main__':
    main()
