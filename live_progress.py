"""Read-only telemetry for ordered Telegram Desktop transfers.

The receipt ledger is authoritative. Open file offsets are estimates only.
No disk probes or process queries run in the HTTP request handler.
"""
import json
import re
import subprocess
import threading
import time
from pathlib import Path
from collections import defaultdict, deque
from storage import BASE, save, sig


def read(p):
    return json.loads(p.read_text())


def offsets(pid=None):
    which = ['-p', str(int(pid))] if pid else ['-c', 'Telegram']
    proc = subprocess.run(['/usr/sbin/lsof', '-anP', *which, '-o', '-Fofn'],
                          capture_output=True, text=True, timeout=8)
    out = {}
    pos = None
    for line in proc.stdout.splitlines():
        if line.startswith('f'):
            pos = None
        if line.startswith(('o0t', 'o0x')):
            try:
                pos = int(line[3:]) if line.startswith('o0t') else int(line[1:], 16)
            except ValueError:
                pos = None
        if line.startswith('n/') and pos is not None:
            out[line[1:]] = max(pos, out.get(line[1:], 0))
    return out


class Rate:
    def __init__(self):
        self.history = deque()
        self.moved = None

    def update(self, now, value):
        h = self.history
        if h and (not 0 <= now - h[-1][0] <= 75 or value < h[-1][1]):
            h.clear()
            self.moved = None
        if h and h[-1][1] < value:
            self.moved = now
        h.append((now, value))
        while len(h) > 2 and now - h[0][0] > 600:
            h.popleft()
        dt = now - h[0][0]
        if not self.moved or now - self.moved >= 60 or dt < 10:
            return 0, 0
        recent = next((p for p in h if now - p[0] <= 45), h[0])
        return (int((value - recent[1]) / max(1, now - recent[0])),
                int((value - h[0][1]) / max(1, dt)) if dt >= 45 else 0)


def original(n):
    return n.split('.zip.')[0]


class Tracker:
    def __init__(self, root, cfg):
        self.root = root
        self.cfg = cfg
        self.last = dict(mac=0, telegram=0)
        self.read_bytes = {}
        self.rates = {k: Rate() for k in self.last}

    def snapshot(self, session, source, outgoing, now):
        cfg, root = self.cfg, self.root
        if session['job'] != cfg['job']:
            raise ValueError('Journal changed')
        allfiles = {v['n']: v for v in session['entries']}
        selected = set(cfg['names'])
        sizes = {n: allfiles[n]['size'] for n in sorted(selected)}
        total = sum(sizes.values())
        received = set(session['confirmed'])
        batches = []
        byfile = {n: [] for n in sizes}
        manifest = {}
        aliases = {}
        stamps = {}
        for b in session['batches']:
            if not any(original(n) in selected for n in b['names']):
                continue
            label = b['group']
            if not re.fullmatch(r'send[0-9]+', label):
                raise ValueError('Invalid group')
            records = read(root / (label+'.json'))
            if [r['name'] for r in records] != b['names']:
                raise ValueError('Staging mismatch')
            for r in records:
                n = r['name']
                if n in manifest or Path(n).name != n:
                    raise ValueError('Duplicate document')
                stamps[n] = r['stamp'][:4]
                manifest[n] = (str(root / label / n), r['stamp'][2])
                if r.get('group') and Path(r['group']).name == r['group']:
                    aliases[n] = str(root / r['group'] / n)
                byfile[original(n)].append(n)
            batches.append(b)
        # Use original byte counts, excluding ZIP headers, for all three meters.
        weights = {}
        complete = set()
        for f, docs in byfile.items():
            left = sizes[f]
            for n in docs:
                weights[n] = min(left, manifest[n][1])
                left -= weights[n]
            if left == 0 and len(docs) == cfg['parts'][f]:
                complete.add(f)
        confirmed = sum(w for n, w in weights.items() if n in received)
        queued = sum(weights.values())
        done = {f for f in complete if set(byfile[f]) <= received}
        by_record = defaultdict(list)
        by_day = defaultdict(set)
        for name in sizes:
            by_record[allfiles[name]['record']].append(name)
            by_day[allfiles[name]['day']].add(name)
        ids = set(by_record)
        done_count = len(ids - {allfiles[n]['record'] for n in selected - done})
        prepared = set(cfg['initial'])
        for f in selected - prepared:
            prefix = cfg['stage'][f]
            if (root / (prefix+'.json')).is_file():
                prepared.add(f)
        mac_done = sum(sizes[n] for n in prepared)
        reading = next((n for n in sizes if n not in prepared and str(Path(session['card'])/n) in source), '')
        copied = mac_done
        if reading:
            order = cfg['order']
            copied = sum(sizes[n] for n in prepared | set(order[:order.index(reading)]))
            copied += min(sizes[reading], source[str(Path(session['card'])/reading)])
        pending = [n for n in manifest if n not in received]
        positions = []
        for i, n in enumerate(pending):
            path, size = manifest[n]
            if path in outgoing:
                positions.append((i, n, outgoing[path]))
            elif aliases.get(n) in outgoing:
                # macOS may report either of the two hard links in the spool.
                try:
                    if Path(path).samefile(aliases[n]):
                        positions.append((i, n, outgoing[aliases[n]]))
                except OSError:
                    continue
        # This queue is sequential. Moving past a document estimates that its
        # bytes were sent. Only the receipt ledger can certify a delivery.
        current, part_pos, part_size = '', 0, 0
        passed = self.read_bytes
        if positions:
            for n in pending[:positions[0][0]]:
                passed[n] = weights[n]
            for _, n, offset in positions:
                # Charge the end of a split archive only when the last actual
                # byte has been read, even when its ZIP header adds a few bytes.
                actual = manifest[n][1]
                at = weights[n] * min(actual, max(0, offset)) // max(1, actual)
                passed[n] = max(passed.get(n, 0), at)
            _, current, part_pos = positions[-1]
            part_size = manifest[current][1]
        for n in manifest:
            if n in received:
                passed[n] = weights[n]
            passed[n] = min(weights[n], max(0, passed.get(n, 0)))
        transferred = sum(passed[n] for n in manifest)
        # Missing handles can be normal between parts. Never apply another
        # recording's progress to the current one or treat an offset as proof.
        read_docs = {n for n in manifest if passed[n] == weights[n]}
        active = session['status'] == 'active'
        result = dict(job=cfg['job'], total=total, queued=queued, confirmed=confirmed,
                      count=len(ids), delivered=done_count, prepared=mac_done,
                      files=len(selected), verified=len(prepared), documents=sum(cfg['parts'].values()),
                      received=len(manifest)-len(pending), pending=len(pending),
                      remaining=sum(cfg['parts'].values())-len(manifest),
                      timestamp=int(now), active=active, finished=done_count == len(ids),
                      reading=reading, sending=current, partPos=min(part_pos, part_size),
                      partSize=part_size, days=sorted({allfiles[n]['day'] for n in selected}))
        for key, value, ceiling in [('mac', copied, total), ('telegram', transferred, queued)]:
            value = min(ceiling, max(value, self.last[key] if key=='mac' else 0))
            self.last[key] = value
            speed, avg = self.rates[key].update(now, value)
            result[key] = dict(at=value, left=total-value, speed=speed if active and value < total else 0,
                               eta=round((total-value)/avg) if active and avg and value < total else None)
        # Availability is a point-in-time observation. A prepared volume may
        # already have been reclaimed, and two staging paths can be hard links.
        def on_disk(name):
            for candidate in (manifest[name][0], aliases.get(name)):
                if not candidate:
                    continue
                try:
                    if sig(Path(candidate))[:4] == stamps[name]:
                        return True
                except (OSError, ValueError):
                    continue
            return False

        local = {f: ('raw' if byfile[f] == [f] else 'zip')
                 for f in complete if all(on_disk(n) for n in byfile[f])}
        # Expose the per-record status without changing the library's verified locations.
        records = {}
        for ident, members in by_record.items():
            docs = [n for f in members for n in byfile[f]]
            ready = all(f in prepared for f in members)
            delivered = all(f in done for f in members)
            sent = delivered or (all(f in complete for f in members) and set(docs) <= read_docs)
            state = ('received' if delivered else 'checking' if sent else 'sending' if current in docs and not result['finished']
                     else 'queued' if docs else 'staged' if ready else 'copying' if reading in members else 'planned')
            records[ident] = dict(state=state, sent=sent, docs=len(docs),
                                  at=sum(passed[n] for n in docs), size=sum(sizes[f] for f in members),
                                  localFiles={f:local[f] for f in members if f in local},
                                  receivedFiles=[f for f in members if f in done],
                                  confirmed=sum(n in received for n in docs))
        result['records'] = records
        result['sent'] = sum(r['sent'] for r in records.values())
        result['waitingCheck'] = len(read_docs - received)
        result['pendingSend'] = len(manifest) - len(read_docs)
        result['toSend'] = len(ids) - result['sent']
        if sum(r['at'] for r in records.values()) != result['telegram']['at']:
            raise ValueError('Inconsistent transfer totals')
        # Show only this run, ordered by day of capture (not Telegram message date).
        days = []
        for day in result['days']:
            subset = by_day[day]
            recs = {allfiles[n]['record'] for n in subset}
            daily = dict(day=day, count=len(recs), size=sum(sizes[n] for n in subset),
                         sent=sum(records[i]['sent'] for i in recs),
                         at=sum(records[i]['at'] for i in recs),
                         delivered=sum(records[i]['state']=='received' for i in recs),
                         prepared=len(recs - {allfiles[n]['record'] for n in subset-prepared}),
                         submitted=len(recs - {allfiles[n]['record'] for n in subset-complete}),
                         confirmed=sum(weights[n] for f in subset for n in byfile[f] if n in received))
            daily['left'] = daily['size'] - daily['at']
            days.append(daily)
        result['daily'] = days
        result['partCount'] = cfg['parts'].get(original(current), 0)
        result['ended'] = session.get('finished') if result['finished'] else None
        result['readerDone'] = len(prepared)==len(selected)
        result['summaryVerified'] = (root/'final-proof.json').exists() and result['finished']
        return result


class Monitor:
    def __init__(self, base):
        self.base = base
        self.data = None
        self.tracker = None

    def poll(self):
        cfg = read(self.base / 'ordered-progress.json')
        root = (self.base / 'scratch' / cfg['folder']).resolve()
        if root.parent != (self.base / 'scratch').resolve():
            raise ValueError('Outside scratch')
        if not self.tracker or cfg != self.tracker.cfg:
            self.tracker = Tracker(root, cfg)
            self.saved_at = 0
            try:
                cache = read(root / 'offsets-progress.json')
                if cache['job'] == cfg['job'] and cache['names'] == cfg['names']:
                    values = cache.get('byDocument', {})
                    if isinstance(values, dict):
                        self.tracker.read_bytes = {k:v for k,v in values.items() if type(v) is int and v >= 0}
                    for k, rate in self.tracker.rates.items():
                        pts = cache['history'][k]
                        moved = cache['moved'][k]
                        if (isinstance(pts, list) and pts and len(pts) <= 1024 and
                            all(isinstance(p,list) and len(p)==2 and type(p[0]) in (int,float)
                                and type(p[1]) is int and p[1] >= 0 for p in pts)
                            and (moved is None or type(moved) in (int,float))
                            and 0 <= time.time() - pts[-1][0] <= 75):
                            rate.history.extend(pts)
                            self.tracker.last[k] = pts[-1][1]
                            rate.moved = moved
            except (ValueError, KeyError, TypeError, OSError):
                pass
        journal = (root / cfg['journal']).resolve()
        if journal.parent != root:
            raise ValueError('Outside scratch')
        s = read(journal)
        active = s['status'] == 'active'
        def measure(*args):
            try:
                return offsets(*args) if active else {}
            except (OSError, ValueError, subprocess.TimeoutExpired):
                return {}
        self.data = self.tracker.snapshot(s, measure(cfg['reader']), measure(), time.time())
        if active and time.time() - self.saved_at >= 20:
            self.saved_at = time.time()
            save(root / 'offsets-progress.json', dict(job=cfg['job'], names=cfg['names'],
                 byDocument=self.tracker.read_bytes, history={k: list(r.history) for k, r in self.tracker.rates.items()},
                 moved={k: r.moved for k, r in self.tracker.rates.items()}))

    def run(self):
        while True:
            try:
                self.poll()
            except FileNotFoundError:
                if not (self.base / 'ordered-progress.json').exists():
                    self.data = None
            except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
                pass  # A missing or stale snapshot is explicitly marked in the UI.
            time.sleep(3 if self.data and self.data['active'] else 10)

    def attach(self, jobs):
        data = self.data
        if data:
            for j in jobs:
                if j['id'] == data['job'] and ((j.get('wait') or {}).get('stage') == 'ordered'
                                                or j['state'] == 'done' and data['finished']):
                    j['live'] = dict(data, stale=time.time()-data['timestamp']>30)


monitor = Monitor(BASE)


def start():
    threading.Thread(target=monitor.run, daemon=True, name='DJI progress').start()


def ordered_proofs(base, jobs):
    """Recover exact camera snapshots from a previously completed ordered upload."""
    from storage import remote_groups
    try:
        cfg = read(base / 'ordered-progress.json')
        job = next(j for j in jobs if j['id'] == cfg['job'] and j['state'] == 'done')
        root = base / 'scratch' / cfg['folder']
        path = root / cfg['journal']
        if (root.parent != base / 'scratch' or path.parent != root or path.resolve() != path
                or Path(cfg['journal']).name != cfg['journal']):
            return {}
        journal = read(path)
        if journal['job'] != job['id'] or journal['status'] != 'done':
            return {}
        sent = set(journal['confirmed'])
        groups = {(day, n): tg for day, n, tg in remote_groups(job['verifiedParts'].values())}
        entries = {tuple(e) for e in job['entries']}
        proofs = {}
        for item in journal['entries']:
            n, loc, ident = item['n'], item['loc'], item['record']
            tg = groups.get((item['day'], n))
            if not tg or not tg['complete'] or not tg['sha'] or not loc.startswith('sd'):
                continue
            if (ident, n, loc, item['version']) not in entries:
                continue
            if item['size'] != item['stamp'][2] or tg['size'] != item['size']:
                continue
            if not all(p['record'] == ident and p['file'] == n and p['name'] in sent
                       and p.get('partsha') for p in tg['parts']):
                continue
            proofs[str(Path(journal['card']) / n)] = [loc, item['stamp'], tg['sha']]
        return proofs
    except (OSError, ValueError, TypeError, KeyError, IndexError, StopIteration, AttributeError):
        return {}


def staged_removal(engine, ids):
    """Select only completed, receipt-audited temporary documents and their known aliases."""
    from storage import need
    base = engine.lib.base
    cfg = read(base / 'ordered-progress.json')
    root = base / 'scratch' / cfg['folder']
    need(root.resolve() == root and root.parent == base/'scratch' and
         Path(cfg['journal']).name == cfg['journal'], 'Проверь папку временных файлов')
    journal = read(root / cfg['journal'])
    need(journal['job'] == cfg['job'] and journal['status'] == 'done' and
         any(j['id']==cfg['job'] and j['state']=='done' for j in engine.jobs) and
         all(j['state'] in ('done','cancelled') for j in engine.jobs), 'Сначала заверши очередь')
    sent = set(journal['confirmed'])
    paths = {}
    for batch in journal['batches']:
        label = batch['group']
        if not re.fullmatch('send[0-9]+', label):
            continue  # Earlier local-only batches do not own Desktop staging aliases.
        need(batch['state']=='confirmed','Сначала заверши очередь')
        for item in read(root / (label + '.json')):
            n = item['name']
            if n in sent and n in batch['names'] and Path(n).name == n:
                paths[n] = (label, item)
    targets, last, detail = [], [], []
    for ident in dict.fromkeys(ids):
        row = engine.lib.rows.get(ident)
        need(row and not row.get('conflict'), 'Список изменился или есть конфликт имён')
        for name, fs in row['files'].items():
            tg = fs.get('tg',{})
            if not tg.get('complete') or not tg.get('sha'):
                continue
            members = []
            for part in tg['parts']:
                n = part['name']
                if n not in paths or not (part.get('desktopAuditedAt') or part.get('desktopVerified')):
                    break
                label, item = paths[n]
                group = item.get('group','')
                need(part.get('staged') == [root.name, group] and
                     re.fullmatch(r'[A-Za-z0-9_-]+',group) and original(n)==name and part.get('partsha'),
                     'Проверь папку временных файлов')
                aliases = []
                for parent in dict.fromkeys((group,label)):
                    p = root / parent / n
                    if not p.exists():
                        continue
                    stamp = sig(p)
                    need(stamp == item['stamp'] and stamp[2] == part['size'],
                         'Временная часть изменилась')
                    aliases.append(dict(path=str(p),sig=stamp))
                if not aliases:
                    break
                members.append(dict(aliases=aliases, sha=part['partsha']))
            if not members or len(members)!=len(tg['parts']):
                continue
            survivor = next((f for loc,f in fs.items() if loc!='tg' and f.get('path') and
                             not f.get('offline') and f['size']==tg['size']),None)
            if not survivor:
                last.append(name)
            targets.append(['staged',dict(members=members,sha=tg['sha'],survivor=survivor)])
            detail.append(dict(name=name,loc='staged',size=sum(p['size'] for p in tg['parts']),
                               path=str(root),count=len(members),kept=[l for l,f in fs.items()
                               if not f.get('offline') and f.get('complete',True)]))
    need(targets,'Нет сверенных временных копий')
    return targets,last,detail,[]
