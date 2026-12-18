"""SF Bay massing. Python 3.10 with requests, shapely 2 and numpy.
DataSF Building Footprints ynuv-fyni (ODC PDDL 1.0). Historical outlines,
not a current survey. Exterior only, CCW, implicit closure. Z is the minimum
ground NAVD88 m. H = median first return minus minimum ground (metres).
"""
import json
from pathlib import Path
import sys
from concurrent.futures import ThreadPoolExecutor
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[2] / '.local/sf2046'
CACHE = ROOT / 'geo'
if (CACHE / 'vendor').exists():
    sys.path.insert(0, str(CACHE / 'vendor'))
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

BASE = 'https://data.sfgov.org/'
BOXES = [
    (37.812, -122.4255, 37.798, -122.405),
    (37.812, -122.406, 37.798, -122.391),
    (37.799, -122.407, 37.791, -122.39),
    (37.792, -122.402, 37.788, -122.386),
]


def fetch(name, path, params=None):
    file = CACHE / name
    if not file.exists():
        with requests.Session() as client:
            retry = Retry(total=3, backoff_factor=.6, status_forcelist=[429,500,502,503,504])
            client.mount('https://', HTTPAdapter(max_retries=retry))
            response = client.get(BASE + path, params=params, timeout=(10, 65))
            response.raise_for_status()
            data = response.json()
            file.write_bytes(response.content)
            print(name, len(data), flush=True)
            return data
    return json.loads(file.read_bytes())


def load(box):
    key = '_'.join(map(str, box))
    rows = fetch(key+'.json', 'resource/ynuv-fyni.json', {
        '$select': 'sf16_bldgid,shape,gnd_min_m,gnd1st_delta,hgt_median_m',
        '$where': 'within_box(shape,' + ','.join(map(str, box)) + ')',
        '$order': 'sf16_bldgid', '$limit': 15000})
    assert 0 < len(rows) < 15000
    return rows


def build(rows):
    buildings = []
    seen = set()
    for uid in sorted(rows):
        row = rows[uid]
        z = float(row['gnd_min_m']) if 'gnd_min_m' in row else None
        h = float(row.get('gnd1st_delta', row.get('hgt_median_m', 0)))
        if h <= 0:
            continue
        for exterior, *_ in row['shape']['coordinates']:
            # Local approximation only controls the 30 cm simplification tolerance.
            p = Polygon([((x + 122.4)*88000, (y - 37.8)*111000) for x,y in exterior])
            if not p.is_valid:
                p = p.buffer(0)
            for part in getattr(p, 'geoms', [p]):
                if part.is_empty or part.area < 1:
                    continue
                simple = orient(part.simplify(.30, preserve_topology=True), sign=1)
                ring = [[round(x/88000-122.4, 9), round(y/111000+37.8, 9)]
                        for x,y in list(simple.exterior.coords)[:-1]]
                check = Polygon(ring)
                assert check.is_valid and check.exterior.is_ccw, uid
                key = check.normalize().wkb
                if key not in seen:
                    seen.add(key)
                    buildings.append(dict(ring=ring, h=h, z=z))
    assert 0 < len(buildings) <= 5000
    tmp = CACHE / 'footprints.tmp'
    tmp.write_text(json.dumps(buildings, allow_nan=False, separators=(',',':')), encoding='utf8')
    tmp.replace(ROOT / 'footprints.json')
    print(len(buildings), 'rings', sum(len(b['ring']) for b in buildings), 'vertices')


def main():
    CACHE.mkdir(exist_ok=True, parents=True)
    meta = fetch('ynuv-fyni.json','api/views/ynuv-fyni.json')
    assert 'pddl/1.0' in meta['license']['termsLink']
    with ThreadPoolExecutor(4) as pool:
        rows = {r['sf16_bldgid']:r for tile in pool.map(load, BOXES) for r in tile}
    print(len(rows), 'unique buildings')
    build(rows)


if __name__ == '__main__':
    main()
