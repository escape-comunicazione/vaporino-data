"""Converte il GTFS di ACTV Navigazione nei JSON leggeri usati dall'app (cartella data/).

Orari in secondi dalla mezzanotte del giorno di servizio (possono superare 86400).
Uso: python tools/genera.py [file.zip]   (senza argomento scarica il feed ufficiale)
"""
import collections, csv, datetime, hashlib, io, json, os, sys, urllib.request, zipfile
from zoneinfo import ZoneInfo

STATIC = 'https://actv.avmspa.it/sites/default/files/attachments/opendata/navigazione/actv_nav.zip'
PREFIX = 'NAV_ACTV_'  # nel tempo reale è AUT_ACTV_
DEST = 'data'
DAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')


def fetch():
    if len(sys.argv) > 1:
        return open(sys.argv[1], 'rb').read()
    req = urllib.request.Request(STATIC, headers={'User-Agent': 'vaporino-data'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def seconds(text):
    h, m, s = text.strip().split(':')
    return int(h) * 3600 + int(m) * 60 + int(s)


def polyline(points):
    """Encoded polyline, precisione 5."""
    out, prev = [], (0, 0)
    for point in points:
        cur = tuple(round(v * 1e5) for v in point)
        for delta in (cur[0] - prev[0], cur[1] - prev[1]):
            v = ~(delta << 1) if delta < 0 else delta << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1f)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        prev = cur
    return ''.join(out)


def build(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))

    def rows(name):
        if name not in z.namelist():
            return []
        with z.open(name) as f:
            return list(csv.DictReader(io.TextIOWrapper(f, 'utf-8-sig')))

    stops = {s['stop_id']: s for s in rows('stops.txt')}
    routes = rows('routes.txt')
    trips = rows('trips.txt')

    times = collections.defaultdict(list)
    for st in rows('stop_times.txt'):
        times[st['trip_id']].append(st)

    points = collections.defaultdict(list)
    for p in rows('shapes.txt'):
        points[p['shape_id']].append((int(p['shape_pt_sequence']), float(p['shape_pt_lat']), float(p['shape_pt_lon'])))

    # calendario: un elemento per servizio
    services = {}

    def service(sid):
        return services.setdefault(sid, {'giorni': '0000000', 'dal': '', 'al': '', 'piu': [], 'meno': []})

    for c in rows('calendar.txt'):
        service(c['service_id']).update(giorni=''.join(c[d] for d in DAYS), dal=c['start_date'], al=c['end_date'])
    for d in rows('calendar_dates.txt'):
        service(d['service_id'])['piu' if d['exception_type'] == '1' else 'meno'].append(d['date'])
    service_ids = sorted(services)
    for s in services.values():
        s['piu'].sort()
        s['meno'].sort()

    shape_ids, patterns, profiles = {}, {}, {}
    used_stops, stop_lines = set(), collections.defaultdict(set)
    runs, skipped, dwell, total = [], 0, 0, 0
    for t in sorted(trips, key=lambda t: t['trip_id']):
        sts = sorted(times.get(t['trip_id'], []), key=lambda s: int(s['stop_sequence']))
        if len(sts) < 2:
            skipped += 1
            continue
        if not t['trip_id'].startswith(PREFIX):
            raise SystemExit('trip_id con prefisso inatteso: ' + t['trip_id'])
        ids = tuple(s['stop_id'] for s in sts)
        missing = [i for i in ids if i not in stops]
        if missing:
            raise SystemExit(f'fermate assenti in stops.txt: {missing[:5]}')
        arr = [seconds(s['arrival_time'] or s['departure_time']) for s in sts]
        dep = [seconds(s['departure_time'] or s['arrival_time']) for s in sts]
        dwell += sum(a != d for a, d in zip(arr[1:-1], dep[1:-1]))
        passing = dep[:-1] + [arr[-1]]  # al capolinea conta l'arrivo
        total += len(sts)

        shape = t.get('shape_id', '')
        if shape and shape not in points:
            shape = ''
        shape_index = shape_ids.setdefault(shape, len(shape_ids)) if shape else -1
        seq = tuple(int(s['stop_sequence']) for s in sts)
        no_board = tuple(i for i, s in enumerate(sts) if s.get('pickup_type') == '1')
        no_alight = tuple(i for i, s in enumerate(sts) if s.get('drop_off_type') == '1')
        key = (t['route_id'], t.get('direction_id', ''), t.get('trip_headsign', ''), ids, seq, shape_index, no_board, no_alight)
        pattern = patterns.setdefault(key, len(patterns))
        offsets = tuple(v - passing[0] for v in passing)
        profile = profiles.setdefault(offsets, len(profiles))
        runs.append([t['trip_id'][len(PREFIX):], pattern, service_ids.index(t['service_id']), passing[0], profile])

        used_stops.update(ids)
        for i in ids:
            stop_lines[i].add(t['route_id'])

    stop_list = []
    for sid in sorted(used_stops):
        s = stops[sid]
        stop_list.append({'id': sid, 'nome': s['stop_name'].strip(),
                          'lat': round(float(s['stop_lat']), 6), 'lon': round(float(s['stop_lon']), 6),
                          'linee': sorted(stop_lines[sid])})

    lines = [{'id': r['route_id'], 'nome': r.get('route_short_name', ''), 'desc': r.get('route_long_name', ''),
              'colore': r.get('route_color', ''), 'testo': r.get('route_text_color', '')} for r in routes]

    pattern_list = []
    for (route, direction, headsign, ids, seq, shape, no_board, no_alight) in patterns:
        p = {'linea': route, 'dir': direction, 'verso': headsign, 'fermate': ids, 'seq': seq, 'tracciato': shape}
        if no_board:
            p['noSalita'] = no_board
        if no_alight:
            p['noDiscesa'] = no_alight
        pattern_list.append(p)

    shapes = [polyline([(lat, lon) for _, lat, lon in sorted(points[sid])]) for sid in shape_ids]

    data = {
        'fermate.json': stop_list,
        'linee.json': lines,
        'calendario.json': [services[s] for s in service_ids],
        # corsa: [id senza prefisso, percorso, servizio, partenza, profilo]
        'corse.json': {'prefisso': PREFIX, 'percorsi': pattern_list, 'profili': list(profiles), 'corse': runs},
        'tracciati.json': shapes,
    }

    # controlli
    if not runs or not stop_list:
        raise SystemExit('nessuna corsa o fermata: feed non valido')
    offsets_by_index = list(profiles)
    rebuilt = sum(len(offsets_by_index[r[4]]) for r in runs)
    if rebuilt != total:
        raise SystemExit(f'orari ricostruiti {rebuilt}, attesi {total}')
    today = datetime.datetime.now(ZoneInfo('Europe/Rome'))
    day = today.strftime('%Y%m%d')
    active = {i for i, sid in enumerate(service_ids)
              if (s := services[sid]) and day not in s['meno']
              and (day in s['piu'] or (s['dal'] <= day <= s['al'] and s['giorni'][today.weekday()] == '1'))}
    today_runs = sum(r[2] in active for r in runs)
    if not today_runs:
        raise SystemExit(f'nessuna corsa attiva oggi ({day}): feed scaduto o non ancora valido')

    print(f'fermate {len(stop_list)} | linee {len(lines)} | corse {len(runs)} (scartate {skipped}) | orari {total}')
    print(f'percorsi {len(pattern_list)} | profili {len(profiles)} | tracciati {len(shapes)} | corse oggi {today_runs}')
    print(f'fermate intermedie con arrivo diverso dalla partenza: {dwell}')
    return data


def main():
    data = build(fetch())
    files = {name: json.dumps(v, ensure_ascii=False, separators=(',', ':')).encode() for name, v in data.items()}
    digest = hashlib.sha256(b''.join(files[n] for n in sorted(files))).hexdigest()[:12]
    os.makedirs(DEST, exist_ok=True)
    stamp = os.path.join(DEST, 'aggiornato.txt')
    if os.path.isfile(stamp) and open(stamp).read().split()[-1:] == [digest]:
        print('dati invariati')
        return
    for name, content in files.items():
        with open(os.path.join(DEST, name), 'wb') as f:
            f.write(content)
        print(f'{name}: {len(content)} byte')
    with open(stamp, 'w') as f:
        f.write(f'{datetime.date.today().isoformat()} {digest}\n')


if __name__ == '__main__':
    main()
