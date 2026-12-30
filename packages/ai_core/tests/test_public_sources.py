import json
from datetime import UTC,datetime,timedelta

import httpx
import pytest

from packages.ai_core.public_sources import PublicSourceError,PublicVideoCollector,parse_video

URL='https://www.tiktok.com/@kenh.viet/video/750000000000000001'


def page(**changes):
    item={'id':'750000000000000001','desc':'Mình trải nghiệm túi xách có ngăn tiện lợi.','createTime':'1700000000',
          'author':{'id':'700000000000000001','uniqueId':'kenh.viet','nickname':'Kênh Việt'},'authorStats':{'followerCount':25000},
          'stats':{'playCount':1500,'diggCount':50,'commentCount':2,'shareCount':1,'collectCount':'3'},**changes}
    payload={'__DEFAULT_SCOPE__':{'webapp.video-detail':{'statusCode':0,'itemInfo':{'itemStruct':item}}}}
    return '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'+json.dumps(payload)+'</script>'


def test_public_metadata_preserves_real_times_counts_and_provenance():
    value=parse_video(page(),URL,expected_author_id='700000000000000001',observed_at=datetime.now(UTC).isoformat())
    assert value['paid_provider_used'] is False and value['provider']=='tiktok/public-web'
    assert value['row']['collectCount']==3 and value['row']['authorMeta']['fans']==25000
    assert value['row']['createTimeISO'].startswith('2023-11-14') and len(value['source_html_sha256'])==64


@pytest.mark.parametrize('html,author,url',[
    ('<html>Please verify</html>','700000000000000001',URL),
    (page(),'999999999999999999',URL),
    (page(createTime='9999999999'),'700000000000000001',URL),
    (page(),'700000000000000001','https://evil.invalid/video/750000000000000001'),
    (page(stats={'playCount':True}),'700000000000000001',URL),
])
def test_public_collector_rejects_challenges_wrong_identity_future_data_and_bad_counters(html,author,url):
    with pytest.raises(PublicSourceError):parse_video(html,url,expected_author_id=author,observed_at=datetime.now(UTC).isoformat())


def test_public_collector_uses_cache_and_never_follows_redirect(tmp_path):
    requests=[]
    def transport(request):
        requests.append(request)
        assert request.url.host=='www.tiktok.com' and 'authorization' not in request.headers and 'cookie' not in request.headers
        return httpx.Response(200,text=page())
    collector=PublicVideoCollector(tmp_path,delay_seconds=.5,transport=httpx.MockTransport(transport))
    try:
        first=collector.fetch(URL,'700000000000000001')
        assert collector.fetch(URL,'700000000000000001')==first and len(requests)==1
        with pytest.raises(PublicSourceError):collector.fetch(URL,'999999999999999999')
    finally:collector.close()


def test_first_public_observation_records_id_without_claiming_prior_verification(tmp_path):
    collector=PublicVideoCollector(tmp_path,delay_seconds=.5,transport=httpx.MockTransport(lambda r:httpx.Response(200,text=page())))
    try:
        value=collector.fetch_discovered(URL)
        assert value['identity_evidence']=='first_public_observation'
        assert value['row']['authorMeta']['id']=='700000000000000001'
        with pytest.raises(PublicSourceError):collector.fetch(URL,None)
        assert collector.fetch(URL,'700000000000000001')==value
    finally:collector.close()


def test_discovery_still_requires_canonical_author_and_id(tmp_path):
    collector=PublicVideoCollector(tmp_path,delay_seconds=.5,transport=httpx.MockTransport(lambda r:httpx.Response(200,text=page(author={'id':'bad','uniqueId':'other'}))))
    try:
        with pytest.raises(PublicSourceError):collector.fetch_discovered(URL)
        assert not list(tmp_path.glob('*.json'))
    finally:collector.close()


def test_private_metadata_is_refused_even_when_embedded_in_a_public_response():
    with pytest.raises(PublicSourceError,match='Private'):
        parse_video(page(author={'id':'700000000000000001','uniqueId':'kenh.viet','privateAccount':True}),
                    URL,expected_author_id='700000000000000001',observed_at=datetime.now(UTC).isoformat())


def test_fresh_observation_preserves_old_approved_source_file(tmp_path):
    old=parse_video(page(),URL,expected_author_id='700000000000000001',observed_at=(datetime.now(UTC)-timedelta(hours=2)).isoformat())
    path=tmp_path/'750000000000000001.json';path.write_text(json.dumps(old),encoding='utf-8');original=path.read_bytes()
    requests=[]
    def transport(request):requests.append(request);return httpx.Response(200,text=page(stats={'playCount':1800}))
    collector=PublicVideoCollector(tmp_path,delay_seconds=.5,cache_max_age_seconds=600,transport=httpx.MockTransport(transport))
    try:
        fresh=collector.fetch_discovered(URL)
        assert fresh['row']['playCount']==1800 and fresh['observed_at']!=old['observed_at']
        assert path.read_bytes()==original and len(list(tmp_path.glob('*.json')))==2
        assert collector.fetch_discovered(URL)==fresh and len(requests)==1
    finally:collector.close()


def test_http_redirect_is_not_followed_to_a_different_host(tmp_path):
    requests=[]
    def transport(request):requests.append(request);return httpx.Response(302,headers={'Location':'https://evil.invalid/private'})
    collector=PublicVideoCollector(tmp_path,delay_seconds=.5,transport=httpx.MockTransport(transport))
    try:
        with pytest.raises(PublicSourceError,match='HTTP 302'):collector.fetch_discovered(URL)
        assert len(requests)==1 and not list(tmp_path.glob('*.json'))
    finally:collector.close()
