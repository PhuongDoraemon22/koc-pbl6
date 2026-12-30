"""Add source-linked public posts for existing under-supported AF cohorts.

Candidates must already exist in the reviewed KOC directory and match their
immutable TikTok creator ID. Public-page reads are rate bounded and every post
is committed through the Admin review/import RPC with training excluded.
"""
import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime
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
from apps.backend.app.modules.metrics import post_metrics, cohort_tier
from packages.ai_core.public_sources import PublicVideoCollector, PublicSourceError, PUBLIC_URL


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
    parser.add_argument('--candidate-file', type=Path, default=ROOT / 'data/reports/ai-discovery-candidates.json')
    parser.add_argument('--limit', type=int, default=80)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    gateway = SupabaseGateway(Settings.load())
    account = next(a for a in json.loads(args.accounts_file.read_text(encoding='utf-8-sig'))['accounts']
                   if a['role'] == 'system_admin')
    auth = AuthService(gateway)
    session = auth.login(LoginData(email=account['email'], password=account['password'])).session
    identity = auth.authenticate({'access_token': session.access_token, 'refresh_token': session.refresh_token,
                                  'expires_at': session.expires_at})
    with gateway.client(admin=True) as client:
        profiles = read_all(client, 'koc_profiles',
                            'id,handle,platform,platform_user_id,categories,follower_count,metadata')
        observations = read_all(client, 'koc_post_observations',
            'koc_id,post_key,published_at,observed_at,views,likes,comments,shares,saves,followers_at_post,source,source_url,is_demo')
    profiles = [p for p in profiles if p['platform'] == 'TikTok' and p['metadata'].get('is_demo') not in (True, 'true')]
    by_id = {p['id']: p for p in profiles}
    by_handle = {p['handle']: p for p in profiles}
    posts = defaultdict(list)
    for row in observations:
        if row['koc_id'] in by_id:
            posts[row['koc_id']].append(row)
    now = datetime.now(UTC)
    metric = {p['id']: post_metrics(posts[p['id']], p.get('follower_count'), as_of=now, window_days=90)
              for p in profiles}
    group_all, group_ready = defaultdict(set), defaultdict(set)
    for p in profiles:
        tier = cohort_tier(p.get('follower_count'))
        if not tier:
            continue
        for category in {x for x in p.get('categories', []) if '?' not in x and '\ufffd' not in x}:
            group = (category, tier)
            group_all[group].add(p['id'])
            if metric[p['id']]['af_raw'] is not None:
                group_ready[group].add(p['id'])

    candidates_file = json.loads(args.candidate_file.read_text(encoding='utf-8-sig'))
    candidates = defaultdict(list)
    for category_group in candidates_file:
        category = category_group['category']
        for item in category_group.get('candidates', []):
            p = by_handle.get(item.get('handle'))
            if not p or p['platform_user_id'] != str(item.get('platform_user_id') or ''):
                continue
            if category not in {x for x in p.get('categories', []) if '?' not in x and '\ufffd' not in x}:
                continue
            tier = cohort_tier(p.get('follower_count'))
            group = (category, tier)
            if group not in group_all or p['id'] in group_ready[group]:
                continue
            sources = [s.get('url') for s in item.get('sources', []) if PUBLIC_URL.fullmatch(s.get('url') or '')]
            if sources:
                candidates[group].append((p, sources))

    plan, used = [], set()
    for group in sorted(group_all):
        needed = max(0, 2 - len(group_ready[group]))
        pool = sorted(candidates[group], key=lambda item: (-len(item[1]), -int(item[0].get('follower_count') or 0), item[0]['handle']))
        for p, urls in pool:
            if not needed:
                break
            if p['id'] in used:
                continue
            url = next((u for u in urls if not any(o['koc_id'] == p['id'] and o['source_url'] == u for o in observations)), urls[0])
            plan.append({'category': group[0], 'tier': group[1], 'handle': p['handle'],
                         'profile_id': p['id'], 'platform_user_id': p['platform_user_id'], 'url': url})
            used.add(p['id']); needed -= 1
    plan = plan[:args.limit]
    receipt = {'started_at': now.isoformat(), 'paid_provider_used': False, 'training_labels_approved': False,
               'weak_cohorts_seen': sum(len(group_ready[g]) < 2 for g in group_all),
               'candidate_profiles_selected': len(plan), 'results': []}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    def save():
        receipt['counts'] = dict(Counter(r['status'] for r in receipt['results']))
        args.report.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    collector = PublicVideoCollector(ROOT / 'data/raw/tiktok-public-videos', delay_seconds=1.25, cache_max_age_seconds=3600)
    service = KocImportService(gateway)
    try:
        for item in plan:
            record = {k: item[k] for k in ('category', 'tier', 'handle', 'url')}
            try:
                src = collector.fetch(item['url'], item['platform_user_id'])
                row = dict(src['row']); row['authorMeta'] = dict(row['authorMeta']); row['authorMeta'].pop('signature', None)
                record.update(post_key=row['id'], observed_at=src['observed_at'], published_at=row['createTimeISO'],
                              followers_at_measure=row['authorMeta']['fans'], source_html_sha256=src['source_html_sha256'])
                required = ('playCount', 'diggCount', 'commentCount', 'shareCount')
                if not row['playCount'] or not row['authorMeta']['fans'] or any(row[k] is None for k in required):
                    record['status'] = 'incomplete_er_af_inputs'
                else:
                    options = ImportOptions(observed_at=src['observed_at'], category=item['category'], source_url=src['source_url'],
                        request_id=uuid5(NAMESPACE_URL, 'af-cohort:' + src['source_url'] + src['observed_at']), provider='tiktok/public-web')
                    content = json.dumps([row], ensure_ascii=False).encode()
                    try:
                        preview = service.prepare(identity, content, 'public-' + row['id'] + '.json', options)
                    except AppError as exc:
                        age = (datetime.now(UTC) - options.observed_at).total_seconds()
                        if exc.status_code != 422 or not 0 <= age <= 10:
                            raise
                        time.sleep(5)
                        preview = service.prepare(identity, content, 'public-' + row['id'] + '.json', options)
                    batch = preview.get('batch') or {}
                    if not batch.get('can_commit'):
                        record.update(status='validation_failed', errors=preview.get('errors'), warnings=batch.get('warnings'))
                    else:
                        assert batch['exclude_from_ai_training'] and batch['post_count'] == 1
                        assert batch['profiles'][0]['platform_user_id'] == item['platform_user_id']
                        assert batch['posts'][0]['post_key'] == row['id']
                        result = service.decide(identity, batch['id'], ImportDecision(action='commit',
                            request_id=uuid5(NAMESPACE_URL, 'af-cohort-commit:' + src['source_url'] + src['observed_at']),
                            expected_updated_at=batch['updated_at'], acknowledge_display_rights=True))
                        record.update(status=result['status'], batch_id=batch['id'],
                                      observations_inserted=result['observations_inserted'],
                                      saves_present=row['collectCount'] is not None)
            except AppError as exc:
                record.update(status='import_error', error_code=exc.status_code, message=str(exc))
                receipt['results'].append(record); save(); print(json.dumps(record, ensure_ascii=True), flush=True)
                if exc.status_code in (401, 403, 409, 422):
                    receipt['stopped_reason'] = 'Import rejected; stopped for inspection'; break
                continue
            except (PublicSourceError, httpx.HTTPError, ValueError) as exc:
                record.update(status='unavailable', error=str(exc)[:180] if isinstance(exc, PublicSourceError) else type(exc).__name__)
                receipt['results'].append(record); save(); print(json.dumps(record, ensure_ascii=True), flush=True)
                if isinstance(exc, PublicSourceError) and any(code in str(exc) for code in ('403', '429')):
                    receipt['stopped_reason'] = 'Public source access/rate limit'; break
                continue
            receipt['results'].append(record); save()
            print(json.dumps({k: record[k] for k in ('category', 'tier', 'handle', 'status')}, ensure_ascii=True), flush=True)
    finally:
        collector.close(); receipt['finished_at'] = datetime.now(UTC).isoformat(); save()
    print(json.dumps(receipt['counts']), flush=True)


if __name__ == '__main__':
    main()
