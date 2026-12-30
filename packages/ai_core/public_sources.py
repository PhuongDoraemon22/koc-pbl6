"""Free acquisition of metadata present in ordinary public TikTok video HTML.

No cookies, signed endpoints, proxy rotation, login, challenge solving, paid
provider, or media downloads. A missing public item is a recorded failure.
"""
import hashlib
import json
import re
import ssl
import time
from datetime import UTC,datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import httpx

PUBLIC_URL=re.compile(r'https://www\.tiktok\.com/@([A-Za-z0-9._]+)/(video|photo)/([0-9]{5,40})\Z')
MAX_HTML_BYTES=2*1024*1024


class PublicSourceError(ValueError):pass


class PublicDataParser(HTMLParser):
    def __init__(self):super().__init__();self.active=False;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=='script' and dict(attrs).get('id')=='__UNIVERSAL_DATA_FOR_REHYDRATION__':self.active=True
    def handle_endtag(self,tag):
        if tag=='script':self.active=False
    def handle_data(self,text):
        if self.active:self.parts.append(text)


def count(value):
    if isinstance(value,bool):raise PublicSourceError('Invalid public counter')
    if value is None:return None
    if isinstance(value,str) and re.fullmatch(r'[0-9]{1,19}',value):value=int(value)
    if type(value) is not int or not 0<=value<=9223372036854775807:raise PublicSourceError('Invalid public counter')
    return value


def parse_video(html,url,*,expected_author_id,observed_at):
    match=PUBLIC_URL.fullmatch(url)
    if not match:raise PublicSourceError('Only canonical public TikTok video/photo URLs are accepted')
    handle,_,post_id=match.groups()
    parser=PublicDataParser();parser.feed(html)
    if not parser.parts:raise PublicSourceError('No public video metadata; no attempts to bypass the page')
    try:
        payload=json.loads(''.join(parser.parts))
        detail=payload['__DEFAULT_SCOPE__']['webapp.video-detail']
        if detail.get('statusCode')!=0:raise PublicSourceError('Public video unavailable')
        item=detail['itemInfo']['itemStruct'];author=item['author']
        if author.get('privateAccount') is True:raise PublicSourceError('Private creator metadata is not collected')
        if str(item['id'])!=post_id or author['uniqueId'].lower()!=handle.lower() or str(author['id'])!=str(expected_author_id):
            raise PublicSourceError('Public video/creator identity mismatch')
        caption=item.get('desc')
        if not isinstance(caption,str) or not 1<=len(caption)<=10000:raise PublicSourceError('Missing/oversized public caption')
        published=datetime.fromtimestamp(count(item['createTime']),UTC)
        observed=datetime.fromisoformat(str(observed_at).replace('Z','+00:00'))
        if observed.tzinfo is None or published>observed:raise PublicSourceError('Invalid public publication/observation time')
        stats=item.get('stats') or {};profile_stats=item.get('authorStats') or {}
        result={'id':post_id,'text':caption,'createTimeISO':published.isoformat(),'webVideoUrl':url,
            'authorMeta':{'id':str(author['id']),'name':author['uniqueId'],'nickName':author.get('nickname') or author['uniqueId'],
                'signature':author.get('signature'),'profileUrl':'https://www.tiktok.com/@'+author['uniqueId'],
                'fans':count(profile_stats.get('followerCount'))},
            **{key:count(stats.get(key)) for key in ('playCount','diggCount','commentCount','shareCount','collectCount')}}
        return {'provider':'tiktok/public-web','observed_at':observed.isoformat(),'source_url':url,'source_html_sha256':hashlib.sha256(html.encode('utf-8')).hexdigest(),
                'is_public_html':True,'paid_provider_used':False,'row':result}
    except (KeyError,TypeError,OverflowError,OSError,json.JSONDecodeError):
        raise PublicSourceError('Malformed/incomplete public video metadata') from None


class PublicVideoCollector:
    def __init__(self,cache_dir,*,delay_seconds=1.0,transport=None,cache_max_age_seconds=None):
        if delay_seconds<.5:raise ValueError('Public collection must be rate bounded')
        if cache_max_age_seconds is not None and cache_max_age_seconds<60:raise ValueError('Cache freshness must be at least one minute')
        self.folder=Path(cache_dir);self.folder.mkdir(parents=True,exist_ok=True)
        self.delay=delay_seconds;self.last_request=0.
        self.cache_max_age=cache_max_age_seconds
        self.client=httpx.Client(verify=ssl.create_default_context(),timeout=httpx.Timeout(20,connect=8),follow_redirects=False,transport=transport)

    def close(self):self.client.close()

    def fetch(self,url,expected_author_id):
        if not re.fullmatch(r'[0-9]{5,40}',str(expected_author_id)):
            raise PublicSourceError('An existing source requires its immutable creator ID')
        return self._fetch(url,expected_author_id)

    def fetch_discovered(self,url):
        """First observation of an indexed public URL; record its public ID.

        This is discovery, not a claim to match a previously verified creator.
        The canonical URL, video ID and author handle must still match.
        """
        return self._fetch(url,None)

    def _fetch(self,url,expected_author_id):
        match=PUBLIC_URL.fullmatch(url)
        if not match:raise PublicSourceError('Public video URL outside allowlist')
        cache=self.folder/(match.group(3)+'.json')
        candidates=[cache] if self.cache_max_age is None else [*sorted(self.folder.glob(match.group(3)+'.*.json'),key=lambda p:p.name,reverse=True),cache]
        for candidate in candidates:
            if not candidate.is_file():continue
            value=json.loads(candidate.read_text(encoding='utf-8'))
            if value['source_url']!=url or (expected_author_id is not None and value['row']['authorMeta']['id']!=str(expected_author_id)):raise PublicSourceError('Cached identity mismatch')
            if self.cache_max_age is not None:
                stamp=datetime.fromisoformat(value['observed_at'].replace('Z','+00:00'))
                if stamp.tzinfo is None or not 0<=(datetime.now(UTC)-stamp).total_seconds()<=self.cache_max_age:continue
            return value
        time.sleep(max(0,self.delay-(time.monotonic()-self.last_request)))
        self.last_request=time.monotonic()
        with self.client.stream('GET',url) as response:
            if response.status_code!=200:raise PublicSourceError('Public page returned HTTP '+str(response.status_code))
            content=bytearray()
            for chunk in response.iter_bytes():
                content.extend(chunk)
                if len(content)>MAX_HTML_BYTES:raise PublicSourceError('Public page exceeds bounded HTML size')
        observed=datetime.now(UTC).isoformat()
        html=content.decode('utf-8')
        discovered=expected_author_id is None
        if discovered:
            parser=PublicDataParser();parser.feed(html)
            try:
                expected_author_id=str(json.loads(''.join(parser.parts))['__DEFAULT_SCOPE__']['webapp.video-detail']['itemInfo']['itemStruct']['author']['id'])
            except (KeyError,TypeError,json.JSONDecodeError):
                raise PublicSourceError('No public author metadata; no bypass attempted') from None
            if not re.fullmatch(r'[0-9]{5,40}',expected_author_id):raise PublicSourceError('Malformed public creator ID')
        return_value=parse_video(html,url,expected_author_id=expected_author_id,observed_at=observed)
        return_value['identity_evidence']='first_public_observation' if discovered else 'matched_existing_source_creator_id'
        # Preserve the original observation used by reviewed snapshots. A new
        # measurement gets its own file, retaining the actual collection time.
        if cache.exists():cache=self.folder/(match.group(3)+'.'+datetime.now(UTC).strftime('%Y%m%dT%H%M%S%f')+'.json')
        cache.write_text(json.dumps(return_value,ensure_ascii=False,indent=2),encoding='utf-8')
        return return_value
