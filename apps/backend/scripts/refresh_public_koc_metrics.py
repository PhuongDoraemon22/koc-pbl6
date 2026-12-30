"""Refresh known public TikTok posts through the reviewed Admin import workflow.

No paid collector or training-label approval. Credentials stay in the local
account file. Each observation keeps the time returned by the public collector.
Run without --commit to collect and inspect the receipt before importing.
"""
import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import sys
import time
from uuid import NAMESPACE_URL, uuid5

import httpx

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from apps.backend.app.core.config import Settings
from apps.backend.app.core.errors import AppError
from apps.backend.app.modules.auth.schemas import LoginData
from apps.backend.app.modules.auth.service import AuthService
from apps.backend.app.modules.studio.koc_imports import KocImportService, ImportOptions, ImportDecision
from apps.backend.app.services.supabase import SupabaseGateway
from packages.ai_core.public_sources import PublicVideoCollector, PublicSourceError, PUBLIC_URL


def instant(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def read_all(client, table, columns):
    rows = []
    for offset in range(0, 100000, 500):
        batch = client.table(table).select(columns).order('id').range(offset, offset + 499).execute().data
        rows.extend(batch)
        if len(batch) < 500:
            return rows
    raise ValueError('Inventory exceeds the bounded pagination limit')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--accounts-file', type=Path, required=True)
    parser.add_argument('--handles', required=True, help='Comma-separated existing, reviewed handles')
    parser.add_argument('--limit', type=int, default=100, choices=range(1, 501), metavar='1..500')
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--commit', action='store_true')
    args = parser.parse_args()
    handles = set(args.handles.split(','))
    gateway = SupabaseGateway(Settings.load())
    accounts = json.loads(args.accounts_file.read_text(encoding='utf-8-sig'))['accounts']
    account = next(a for a in accounts if a['role'] == 'system_admin')
    auth = AuthService(gateway)
    session = auth.login(LoginData(email=account['email'], password=account['password'])).session
    identity = auth.authenticate({'access_token': session.access_token, 'refresh_token': session.refresh_token,
                                  'expires_at': session.expires_at})
    with gateway.client(admin=True) as client:
        profiles = read_all(client, 'koc_profiles', 'id,handle,platform_user_id,platform,categories,metadata')
        observations = read_all(client, 'koc_post_observations',
                                'koc_id,post_key,published_at,observed_at,source_url,is_demo')
    profiles = {p['handle']: p for p in profiles if p['handle'] in handles and p['platform'] == 'TikTok'
                and p['metadata'].get('is_demo') not in (True, 'true')}
    if set(profiles) != handles:
        raise ValueError('Every requested handle must already be a reviewed TikTok profile')
    by_id = {p['id']: p for p in profiles.values()}
    observed = {(o['koc_id'], o['post_key'], instant(o['observed_at'])) for o in observations}
    now = datetime.now(UTC)
    candidates = {}
    for o in observations:
        if o['koc_id'] not in by_id or o['is_demo'] or not PUBLIC_URL.fullmatch(o.get('source_url') or ''):
            continue
        p = by_id[o['koc_id']]
        if instant(o['published_at']) < now - timedelta(days=90):
            continue
        key = (p['handle'], o['post_key'])
        if key not in candidates or o['observed_at'] > candidates[key]['observed_at']:
            candidates[key] = {**o, 'handle': p['handle']}
    # Cached public observations can contain recent posts not yet imported.
    for path in (ROOT / 'data/raw/tiktok-public-videos').glob('*.json'):
        source = json.loads(path.read_text(encoding='utf-8'))
        r = source['row']; handle = r['authorMeta']['name']; p = profiles.get(handle)
        if not p or r['authorMeta']['id'] != p['platform_user_id'] or instant(r['createTimeISO']) < now - timedelta(days=90):
            continue
        key = (handle, r['id'])
        candidate = {'handle': handle, 'koc_id': p['id'], 'post_key': r['id'], 'source_url': source['source_url'],
                     'published_at': r['createTimeISO'], 'observed_at': source['observed_at']}
        if key not in candidates or candidate['observed_at'] > candidates[key]['observed_at']:
            candidates[key] = candidate

    counts = Counter(o['handle'] for o in candidates.values())
    def priority(o):
        age = (now - instant(o['published_at'])).total_seconds() / 86400
        is_new = (o['koc_id'], o['post_key'], instant(o['observed_at'])) not in observed
        return (0 if is_new else 1 if 6 <= age <= 8 else 2,
                counts[o['handle']], -instant(o['published_at']).timestamp(), o['post_key'])

    plan = sorted(candidates.values(), key=priority)[:args.limit]
    receipt = {'started_at': now.isoformat(), 'paid_provider_used': False, 'requested_handles': sorted(handles),
               'planned': len(plan), 'commit_requested': args.commit, 'results': []}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    def save():
        receipt['counts'] = dict(Counter(r['status'] for r in receipt['results']))
        args.report.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    collector = PublicVideoCollector(ROOT / 'data/raw/tiktok-public-videos', delay_seconds=1.25, cache_max_age_seconds=3600)
    service = KocImportService(gateway)
    try:
        for o in plan:
            p = profiles[o['handle']]
            record = {'handle': p['handle'], 'post_key': o['post_key'], 'source_url': o['source_url']}
            try:
                src = collector.fetch(o['source_url'], p['platform_user_id'])
                row = dict(src['row']); row['authorMeta'] = dict(row['authorMeta'])
                row['authorMeta'].pop('signature', None)
                record.update(observed_at=src['observed_at'], published_at=row['createTimeISO'],
                              source_html_sha256=src['source_html_sha256'])
                if not row['playCount'] or not row['authorMeta']['fans'] or any(row[k] is None for k in
                        ('diggCount', 'commentCount', 'shareCount', 'collectCount')):
                    record['status'] = 'incomplete'
                elif (p['id'], row['id'], instant(src['observed_at'])) in observed:
                    record['status'] = 'already_imported'
                elif not args.commit:
                    record['status'] = 'collected'
                else:
                    # Category describes the existing profile, not a training label for this post.
                    category = next((c for c in p['categories'] if '?' not in c and '\ufffd' not in c), None)
                    if category is None:
                        raise ValueError('Profile category needs review')
                    key = src['source_url'] + src['observed_at']
                    options = ImportOptions(observed_at=src['observed_at'], category=category,
                        source_url=src['source_url'], request_id=uuid5(NAMESPACE_URL, 'metrics-refresh:' + key),
                        provider='tiktok/public-web')
                    content = json.dumps([row], ensure_ascii=False).encode()
                    try:
                        preview = service.prepare(identity, content, 'public-' + row['id'] + '.json', options)
                    except AppError as exc:
                        age = (datetime.now(UTC) - options.observed_at).total_seconds()
                        if exc.status_code != 422 or not 0 <= age <= 10:
                            raise
                        # Match prepare_public's bounded clock-settling retry.
                        time.sleep(5)
                        preview = service.prepare(identity, content, 'public-' + row['id'] + '.json', options)
                    batch = preview.get('batch') or {}
                    if not batch.get('can_commit') or batch.get('warnings'):
                        record.update(status='needs_review', batch_id=batch.get('id'),
                                      warnings=batch.get('warnings'), errors=preview.get('errors'))
                    else:
                        assert batch['exclude_from_ai_training'] and batch['post_count'] == 1
                        assert batch['profiles'][0]['platform_user_id'] == p['platform_user_id']
                        assert batch['posts'][0]['post_key'] == row['id']
                        result = service.decide(identity, batch['id'], ImportDecision(action='commit',
                            request_id=uuid5(NAMESPACE_URL, 'metrics-refresh-commit:' + key),
                            expected_updated_at=batch['updated_at'], acknowledge_display_rights=True))
                        record.update(status=result['status'], batch_id=batch['id'],
                                      observations_inserted=result['observations_inserted'])
            except AppError as exc:
                record.update(status='import_error', error_code=exc.status_code, message=str(exc))
                receipt['results'].append(record); save()
                receipt['stopped_reason'] = 'Import error requires inspection'
                print(json.dumps(record, ensure_ascii=True), flush=True)
                break
            except (PublicSourceError, httpx.HTTPError, ValueError) as exc:
                record.update(status='unavailable', error=str(exc)[:180] if isinstance(exc, PublicSourceError) else type(exc).__name__)
                receipt['results'].append(record); save()
                print(json.dumps(record, ensure_ascii=True), flush=True)
                if isinstance(exc, PublicSourceError) and any(code in str(exc) for code in ('403', '429')):
                    receipt['stopped_reason'] = 'Public source access/rate limit'; break
                continue
            receipt['results'].append(record); save()
            print(json.dumps({k: record[k] for k in ('handle', 'post_key', 'status')}, ensure_ascii=True), flush=True)
    finally:
        collector.close(); receipt['finished_at'] = datetime.now(UTC).isoformat(); save()
    print(json.dumps(receipt['counts']), flush=True)


if __name__ == '__main__':
    main()
