"""Bounded, offline Apify JSON ingestion. No scraping, remote fetch or model training."""

import hashlib
import json
import re
import threading
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictBool, model_validator

from ...core.errors import AppError
from .operations import OperationsService, Payload

MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 500
MAX_CREATORS = 100
COUNT_MAX = 9223372036854775807
PROVIDER = "apify/clockworks-tiktok"
PUBLIC_COLLECTION_LOCK=threading.Lock()


class PublicVideoImport(Payload):
    url: str = Field(min_length=30,max_length=500)
    category: str = Field(min_length=2,max_length=100)
    request_id: UUID

    @model_validator(mode='after')
    def canonical_url(self):
        from packages.ai_core.public_sources import PUBLIC_URL
        if not PUBLIC_URL.fullmatch(self.url):raise ValueError('Cần URL HTTPS www.tiktok.com/@tài_khoản/video/ID hoặc /photo/ID, không kèm tham số.')
        return self


class ImportOptions(Payload):
    observed_at: AwareDatetime
    category: str = Field(min_length=2, max_length=100)
    source_url: str = Field(default="", max_length=500)
    request_id: UUID
    provider: Literal['apify/clockworks-tiktok','tiktok/public-web'] = 'apify/clockworks-tiktok'

    @model_validator(mode="after")
    def valid_source(self):
        if self.observed_at > datetime.now(UTC):
            raise ValueError("Thời điểm thu thập không được ở tương lai.")
        if self.provider=='tiktok/public-web' and not self.source_url:
            raise ValueError('Nguồn TikTok công khai cần URL gốc để truy vết.')
        if self.source_url:
            url = urlsplit(self.source_url)
            if (
                url.scheme != "https"
                or url.hostname != ("console.apify.com" if self.provider=='apify/clockworks-tiktok' else 'www.tiktok.com')
                or url.username
                or url.password
                or url.query
                or url.fragment
                or url.port not in (None, 443)
            ):
                raise ValueError(
                    "Nguồn phải là link HTTPS đúng nhà cung cấp đã chọn, không kèm token hoặc tham số."
                )
        return self


class ImportDecision(Payload):
    action: str = Field(pattern="^(commit|cancel)$")
    request_id: UUID
    expected_updated_at: AwareDatetime
    acknowledge_display_rights: StrictBool = False


class ImportQuery(Payload):
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=20, ge=10, le=20, multiple_of=10)
    search: str = Field(default="", max_length=100)


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _field(row, key):
    nested = row
    for part in key.split("."):
        nested = nested.get(part) if isinstance(nested, dict) else None
    flat = row.get(key)
    if flat is not None and nested is not None and flat != nested:
        raise ValueError(f"Hai giá trị khác nhau cho {key}.")
    return flat if flat is not None else nested


def _text(value, maximum, *, required=False):
    if value is None and not required:
        return None
    if (
        not isinstance(value, str)
        or "\x00" in value
        or len(value.strip()) > maximum
        or (required and not value.strip())
    ):
        raise ValueError("Trường văn bản thiếu hoặc vượt giới hạn.")
    return value.strip()


def _identifier(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (str, int))
        or not re.fullmatch(r"[0-9]{5,40}", str(value))
    ):
        raise ValueError("Thiếu ID nền tảng dạng số; không dùng username thay cho ID.")
    return str(value)


def _count(value, field, warnings):
    if value is None:
        return None
    if isinstance(value, bool):
        raise TypeError(f"{field} phải là số đếm, không phải boolean.")
    if isinstance(value, str):
        if re.fullmatch(r"[0-9]+", value):
            value = int(value)
        elif re.fullmatch(r"[0-9.,]+\s*[KMBkmb]", value.strip()):
            warnings.append(
                f"{field} là số rút gọn; giữ chưa có thay vì đoán giá trị chính xác."
            )
            return None
    if type(value) is not int or not 0 <= value <= COUNT_MAX:
        raise ValueError(f"{field} phải là số nguyên không âm hợp lệ.")
    return value


def _published(row):
    iso, epoch = row.get("createTimeISO"), row.get("createTime")
    try:
        result = (
            datetime.fromisoformat(_text(iso, 64, required=True))
            if iso is not None
            else None
        )
    except (ValueError, TypeError):
        raise ValueError("Ngày đăng ISO chưa hợp lệ.") from None
    if result is not None and result.tzinfo is None:
        raise ValueError("Ngày đăng phải có múi giờ.")
    if epoch is not None:
        if isinstance(epoch, bool) or not isinstance(epoch, (int, float)):
            raise ValueError("createTime không hợp lệ.")
        other = datetime.fromtimestamp(epoch, UTC)
        if result is not None and abs((result - other).total_seconds()) >= 1:
            raise ValueError("Hai thời điểm đăng trong tệp không khớp.")
        result = other
    if result is None:
        raise ValueError("Thiếu ngày đăng có múi giờ.")
    return result.astimezone(UTC)


def public_creator(row, warnings):
    if not isinstance(row, dict) or row.get("error") or row.get("is_demo") is True:
        raise ValueError(
            "Không nhận dòng lỗi, dữ liệu demo hoặc dòng không phải đối tượng."
        )
    if _field(row, "authorMeta.privateAccount") is True:
        raise ValueError("Không nhận tài khoản riêng tư.")
    creator_id = _identifier(_field(row, "authorMeta.id"))
    handle = _text(_field(row, "authorMeta.name"), 100, required=True).removeprefix("@")
    if not re.fullmatch(r"[A-Za-z0-9._]{1,100}", handle):
        raise ValueError("Username TikTok không hợp lệ.")
    return {
        "platform_user_id": creator_id,
        "handle": handle,
        "display_name": _text(_field(row, "authorMeta.nickName"), 200) or handle,
        "bio": _text(_field(row, "authorMeta.signature"), 3000),
        "profile_url": f"https://www.tiktok.com/@{handle}",
        "follower_count": _count(_field(row, "authorMeta.fans"), "followers", warnings),
    }


def normalize_apify(content, filename, options, *, window_days=90):
    if window_days not in (90, 365):
        raise ValueError("Unsupported collection window")
    if (
        not content
        or len(content) > MAX_IMPORT_BYTES
        or not filename
        or not filename.lower().endswith(".json")
    ):
        raise AppError("Chọn tệp JSON có nội dung, tối đa 5 MB.", 422)
    try:
        rows = json.loads(
            content.decode("utf-8-sig"),
            object_pairs_hook=_json_object,
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)),
        )
    except (UnicodeError, ValueError, RecursionError):
        raise AppError(
            "JSON không hợp lệ, trùng tên trường hoặc có số NaN/Infinity.", 422
        ) from None
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_IMPORT_ROWS:
        raise AppError(
            "Cần JSON dạng mảng, từ 1 đến 500 dòng xuất từ TikTok Scraper.", 422
        )
    creators, posts, errors, warnings = {}, {}, [], []
    observed = options.observed_at.astimezone(UTC)
    for index, row in enumerate(rows, 1):
        row_warnings = []
        try:
            profile = public_creator(row, row_warnings)
            creator_id = profile["platform_user_id"]
            prior = creators.get(creator_id)
            if prior:
                for key, value in profile.items():
                    if (
                        prior[key] is not None
                        and value is not None
                        and prior[key] != value
                    ):
                        raise ValueError(
                            "Các dòng cùng ID KOC có thông tin mâu thuẫn; cần tách lần thu thập."
                        )
                    if value is None:
                        profile[key] = prior[key]
            post_id = _identifier(row.get("id"))
            published = _published(row)
            if published > observed:
                raise ValueError("Ngày đăng sau thời điểm thu thập.")
            url = _text(row.get("webVideoUrl"), 500, required=True)
            parsed = urlsplit(url)
            if (
                parsed.scheme != "https"
                or parsed.hostname not in ("tiktok.com", "www.tiktok.com")
                or parsed.username
                or parsed.password
                or parsed.port not in (None, 443)
                or not re.fullmatch(
                    r"/@[A-Za-z0-9._]+/(video|photo)/" + post_id + r"/?", parsed.path
                )
            ):
                raise ValueError("Link bài phải là HTTPS TikTok và khớp ID bài.")
            post = {
                "platform_user_id": creator_id,
                "post_key": post_id,
                "published_at": published.isoformat(),
                "source_url": "https://www.tiktok.com" + parsed.path.rstrip("/"),
                "caption": _text(row.get("text"), 10000),
                **{
                    target: _count(row.get(source), target, row_warnings)
                    for source, target in (
                        ("playCount", "views"),
                        ("diggCount", "likes"),
                        ("commentCount", "comments"),
                        ("shareCount", "shares"),
                        ("collectCount", "saves"),
                    )
                },
            }
            if published < observed - timedelta(days=window_days):
                row_warnings.append(
                    f"Bài ngoài {window_days} ngày so với lần thu thập; không nhập bài này."
                )
            elif (creator_id, post_id) in posts:
                if posts[(creator_id, post_id)] != post:
                    raise ValueError(
                        "Trùng ID bài nhưng số liệu/nội dung khác nhau trong một lần thu thập."
                    )
                row_warnings.append("Dòng trùng hoàn toàn; chỉ giữ một bản đo.")
            else:
                posts[(creator_id, post_id)] = post
            creators[creator_id] = profile
            if any(
                v is None
                for v in (
                    post["views"],
                    post["likes"],
                    post["comments"],
                    post["shares"],
                    post["saves"],
                )
            ):
                row_warnings.append(
                    "Bài thiếu chỉ số; chỉ tính công thức có đủ đầu vào."
                )
            if profile["follower_count"] is None:
                row_warnings.append("Chưa có followers chính xác; không tự điền 0.")
            warnings.extend({"row": index, "message": text} for text in row_warnings)
        except (ValueError, TypeError, OverflowError, OSError) as error:
            errors.append(
                {
                    "row": index,
                    "message": str(error)
                    if isinstance(error, ValueError)
                    else "Dòng có định dạng chưa hợp lệ.",
                }
            )
    if len(creators) > MAX_CREATORS:
        errors.append({"row": 0, "message": "Mỗi lô tối đa 100 hồ sơ KOC."})
    if not posts:
        errors.append(
            {
                "row": 0,
                "message": f"Không có bài hợp lệ trong cửa sổ {window_days} ngày của lần thu thập.",
            }
        )
    payload = {
        "schema_version": 1,
        "provider": options.provider,
        "file_name": filename.replace("\\", "/").split("/")[-1][:200],
        "file_sha256": hashlib.sha256(content).hexdigest(),
        "observed_at": observed.isoformat(),
        "category": options.category,
        "source_url": options.source_url,
        "profiles": sorted(
            creators.values(), key=lambda value: value["platform_user_id"]
        ),
        "posts": sorted(
            posts.values(),
            key=lambda value: (value["platform_user_id"], value["post_key"]),
        ),
        "warnings": warnings[:1000],
        "input_rows": len(rows),
    }
    return {
        "can_prepare": not errors,
        "errors": errors,
        "warnings": warnings[:1000],
        "profile_count": len(creators),
        "post_count": len(posts),
        "payload": payload if not errors else None,
    }


class KocImportService(OperationsService):
    @staticmethod
    def authorize(identity):
        profile = identity["profile"]
        if profile.get("role") != "system_admin" or not profile.get("is_active"):
            raise AppError("Chỉ Admin hệ thống được quản lý nguồn dữ liệu KOC.", 403)

    def call(self, identity, name, params):
        self.authorize(identity)
        return self.rpc(identity, name, params)

    def prepare_public(self,identity,data):
        """One ordinary public URL, then the existing reviewed import preview."""
        import time
        import httpx
        from ...core.config import ROOT
        from packages.ai_core.public_sources import PublicVideoCollector,PublicSourceError
        self.authorize(identity)
        if not PUBLIC_COLLECTION_LOCK.acquire(blocking=False):raise AppError('Đang lấy một nguồn công khai khác. Hãy thử lại sau.',429)
        collector=None
        try:
            time.sleep(1.)
            collector=PublicVideoCollector(ROOT/'data/raw/tiktok-public-videos',cache_max_age_seconds=600)
            source=collector.fetch_discovered(data.url)
        except PublicSourceError as error:
            raise AppError('Chưa lấy được nguồn công khai: '+str(error),422) from None
        except (httpx.HTTPError,OSError,ValueError):
            raise AppError('Nguồn công khai chưa phản hồi hợp lệ. Có thể thử lại sau hoặc nhập JSON có nguồn.',502) from None
        finally:
            if collector is not None:collector.close()
            PUBLIC_COLLECTION_LOCK.release()
        options=ImportOptions(observed_at=source['observed_at'],category=data.category,
                              source_url=data.url,request_id=data.request_id,provider='tiktok/public-web')
        content=json.dumps([source['row']],ensure_ascii=False).encode('utf-8')
        filename='tiktok-public-'+source['row']['id']+'.json'
        settled=False
        try:
            result=self.prepare(identity,content,filename,options)
        except AppError as error:
            # A freshly fetched observation can be a few seconds ahead of the
            # database clock. Keep its original timestamp and the strict SQL
            # check. One bounded retry lets the database clock catch up; an
            # actually invalid payload still fails without any partial write.
            age=(datetime.now(UTC)-options.observed_at).total_seconds()
            if error.status_code!=422 or not 0<=age<=10:raise
            time.sleep(5.)
            settled=True
            result=self.prepare(identity,content,filename,options)
        result['public_collection']={'provider':'tiktok/public-web','observed_at':source['observed_at'],
                                     'source_url':data.url,'source_html_sha256':source['source_html_sha256'],
                                     'paid_provider_used':False,'training_labels_approved':False,
                                     'bounded_persist_retry':settled}
        return result

    def prepare(self, identity, content, filename, options):
        self.authorize(identity)
        result = normalize_apify(content, filename, options,
                                 window_days=365 if options.provider == 'tiktok/public-web' else 90)
        if not result["can_prepare"]:
            return {key: value for key, value in result.items() if key != "payload"}
        batch = self.call(
            identity,
            "koc_import_prepare",
            {"p_request": str(options.request_id), "p_data": result["payload"]},
        )
        return {"can_prepare": True, "errors": [], "batch": batch}

    def list(self, identity, query):
        # The existing RPC returns blocks of 20. Serve smaller pages from those
        # blocks without changing its SQL contract or requiring a migration.
        source_page = (query.page - 1) * query.page_size // 20 + 1
        result = self.call(
            identity,
            "koc_import_catalog",
            {"p_query": {"page": source_page, "search": query.search}},
        )
        if query.page_size == 20:
            return result
        pages = max(1, (result["total"] + query.page_size - 1) // query.page_size)
        page = min(query.page, pages)
        start = (page - 1) * query.page_size - (result["page"] - 1) * 20
        return {
            **result,
            "page": page,
            "page_size": query.page_size,
            "items": result["items"][start : start + query.page_size],
        }

    def detail(self, identity, batch_id):
        return self.call(identity, "koc_import_detail", {"p_batch": str(batch_id)})

    def decide(self, identity, batch_id, data):
        return self.call(
            identity,
            "koc_import_decide",
            {
                "p_batch": str(batch_id),
                "p_request": str(data.request_id),
                "p_version": data.expected_updated_at.isoformat(),
                "p_action": data.action,
                "p_acknowledge": data.acknowledge_display_rights,
            },
        )
