"""Vietnamese AI assistance from authorized, source-linked observations."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import re
from statistics import median
from typing import Annotated, Literal
from uuid import UUID

import numpy as np
from pydantic import Field, StrictBool, model_validator

from packages.ai_core.planning import content_checks, draft_brief, optimize_team
from packages.ai_core.campaign_planning import campaign_teams,VERSION as TEAM_VERSION
from packages.ai_core.profile_quality import creator_role_signal,VERSION as PROFILE_ROLE_VERSION
from packages.ai_core.brief import extract_brief, VERSION as BRIEF_VERSION
from packages.ai_core.campaign_report import summarize_campaign,VERSION as REPORT_VERSION
from packages.ai_core.decision_summary import summarize_decision,VERSION as DECISION_VERSION
from packages.ai_core.portable import ArtifactError, read_bundle
from packages.ai_core.viral_momentum import features_for_post
from packages.ai_core.signals import comment_signals,content_risks,SIGNAL_VERSION,RISK_VERSION
from packages.ai_core.vietnamese import fold, normalize_text
from packages.ai_core.content_writer import replace_shotlist_scene,shotlist_quality,shotlist_scenes,unsupported_claim_flags
from packages.ai_core.similar_creators import (
    MAX_POSTS, VERSION as TOPIC_VERSION, creator_scores, load_projection,
)

from ...core.errors import AppError
from ..metrics import content_creation_score, fit_reference_score, fit_score, passion_point, percentile_rank, ratio
from .operations import OperationsService, Payload
from .kocs import readable_categories


class DiscoveryScope(Payload):
    # UUIDs are only a search scope. All content and permissions come from the caller's RPC.
    candidate_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=500)
    recent_only: StrictBool = False


class RecommendationRequest(DiscoveryScope):
    brief: str = Field(default="", max_length=6000)
    campaign_id: UUID | None = None
    category: str = Field(default="", max_length=100)
    platform: Literal['','TikTok','YouTube','Facebook','Instagram'] = ''
    limit: int = Field(default=10, ge=1, le=30, strict=True)
    max_fee_million: float | None=Field(default=None,ge=0,le=100000000,allow_inf_nan=False,strict=True)

    @model_validator(mode="after")
    def context(self):
        if len(self.brief) < 5 and not self.campaign_id:
            raise ValueError("Cần brief hoặc chiến dịch.")
        return self


class OptimizationRequest(RecommendationRequest):
    budget_million: float = Field(gt=0, le=100000000, allow_inf_nan=False)
    min_count: int = Field(default=1, ge=1, le=20, strict=True)
    max_count: int = Field(default=5, ge=1, le=20, strict=True)
    max_fee_share: float = Field(default=0.4, gt=0, le=1, allow_inf_nan=False)
    required_categories: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def count_order(self):
        if self.min_count > self.max_count:
            raise ValueError("Số lượng tối thiểu lớn hơn tối đa.")
        return self


class ContentCheckRequest(Payload):
    text: str = Field(min_length=5, max_length=12000)
    campaign_id: UUID | None = None
    required_terms: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(default_factory=list, max_length=30)


class CampaignContext(Payload):
    campaign_id: UUID


class ContentGenerateRequest(CampaignContext):
    kind: Literal['caption','video_script']='caption'
    koc_id: UUID | None = None
    scene_number: int | None = Field(default=None,ge=1,le=3)
    shotlist_text: str = Field(default='',max_length=6000)
    instruction: str=Field(default='',max_length=1200)
    audience: str=Field(default='',max_length=200)
    tone: Literal['Gần gũi','Chuyên nghiệp','Vui vẻ','Chân thực']='Gần gũi'
    platform: Literal['TikTok','Facebook','Instagram','YouTube']='TikTok'
    duration_seconds: Literal[15,30,45,60,90]=30
    required_terms: list[Annotated[str,Field(min_length=1,max_length=100)]]=Field(default_factory=list,max_length=15)


class DecisionContext(CampaignContext):
    section: Literal['negotiation','approval']


class MemoryRequest(Payload):
    question: str = Field(min_length=5, max_length=1000)


class BriefFiltersRequest(Payload):
    brief: str = Field(min_length=5,max_length=6000)


class ActivationRequest(Payload):
    active: StrictBool = True
    allow_pilot: StrictBool = False


class AIAssistanceService(OperationsService):
    def __init__(self, gateway, store, encoder):
        super().__init__(gateway)
        self.store, self.encoder = store, encoder
        self.monitoring=None
        self.writer=None

    @staticmethod
    def require_admin(identity):
        if identity["profile"].get("role") != "system_admin" or not identity["profile"].get("is_active"):
            raise AppError("Chỉ Admin hệ thống được quản lý model AI.", 403)

    @staticmethod
    def require_business(identity):
        profile = identity["profile"]
        if profile.get("role") not in {"marketing", "marketing_manager", "business_admin"} or not profile.get("is_active") or not profile.get("company_id"):
            raise AppError("Bạn cần tài khoản doanh nghiệp đang hoạt động để dùng trợ lý AI.", 403)

    def models(self, identity, *, admin=False):
        if admin:
            self.require_admin(identity)
        rows = self.rpc(identity, "ai_runtime_models", {"p_admin": admin})
        if not isinstance(rows, list):
            raise AppError("Phản hồi danh mục model không hợp lệ.", 503)
        result = []
        for row in rows:
            manifest = row["manifest"]
            try:
                self.store.get(row["task"], row["version"])
                local_ready = True
            except (ArtifactError, OSError, ValueError):
                local_ready = False
            result.append({"id": row["id"], "task": row["task"], "version": row["version"], "status": row["status"],
                           "sources_ready": row.get("sources_ready", True),
                           "trained_at": row.get("trained_at"), "local_ready": local_ready, "manifest": manifest})
        return result

    def status(self, identity, *, admin=False):
        models = self.models(identity, admin=admin)
        return {"models": models, "encoder": self.encoder.status(), "language": "vi", "currency": "VND",
                "capabilities": {"semantic_search": self.encoder.status()["ready"],
                                 "category": any(m["task"] == "content_category" and m["status"] == "active" and m["local_ready"] and m["sources_ready"] for m in models),
                                 "sentiment": any(m["task"] == "sentiment" and m["status"] == "active" and m["local_ready"] and m["sources_ready"] for m in models),
                                 "budget_optimization": self.encoder.status()["ready"], "brand_rules": True,
                                 "campaign_memory": self.encoder.status()["ready"],
                                 "trained_er_forecast": any(m["task"] == "er_forecast" and m["status"] == "active" and m["local_ready"] and m["sources_ready"] for m in models),
                                 "viral_momentum_ranker": any(m["task"] == "viral_momentum" and m["status"] == "active" and m["local_ready"] and m["sources_ready"] for m in models)}}

    def import_models(self, identity, content):
        self.require_admin(identity)
        try:
            artifacts = read_bundle(content)
            for artifact, digest in artifacts:
                m = artifact["metadata"]
                if m.get("data_kind") not in {"approved_snapshot", "public_research_dataset"} or not m.get("datasets"):
                    raise ArtifactError("Chỉ nhập model có nguồn dữ liệu thật; không nhập model smoke test/demo.")
            result = []
            for artifact, digest in artifacts:
                # Validate/install first; registration failure leaves only an inactive local file.
                self.store.install(artifact, digest)
                result.append(self.rpc(identity, "ai_runtime_register", {"p_manifest": artifact["metadata"], "p_sha256": digest}))
            return {"models": result, "message": "Đã nhập model. Xem đánh giá trước khi kích hoạt."}
        except (ArtifactError, ValueError, OSError) as error:
            raise AppError(str(error), 422) from None

    def activate(self, identity, model_id, data):
        self.require_admin(identity)
        model = next((m for m in self.models(identity, admin=True) if m["id"] == str(model_id)), None)
        if model is None:
            raise AppError("Không tìm thấy model.", 404)
        if data.active and not model["local_ready"]:
            raise AppError("Chưa có tệp model trên máy chủ. Hãy nhập lại gói Colab trước khi kích hoạt.", 409)
        if data.active and model['task'] == 'er_forecast' and not model['manifest'].get('beats_validation_baseline'):
            raise AppError('Model ER chưa vượt baseline lịch sử trên validation; hãy bổ sung dữ liệu trước khi kích hoạt.', 409)
        if data.active and model['task'] == 'viral_momentum' and not model['manifest'].get('beats_validation_baseline'):
            raise AppError('Model xếp hạng xu hướng chưa vượt baseline trên validation; chưa thể kích hoạt.', 409)
        return self.rpc(identity, "ai_runtime_activate", {"p_model": str(model_id), "p_active": data.active, "p_allow_pilot": data.allow_pilot})

    def active_models(self, identity):
        return {m["task"]: m for m in self.models(identity) if m["status"] == "active" and m["local_ready"] and m["sources_ready"]}

    def corpus(self, identity, campaign_id=None, ids=None, *, category='', platform=''):
        self.require_business(identity)
        if ids is None and (category or platform):
            result=self.rpc(identity,'ai_koc_corpus_filtered',{'p_campaign':str(campaign_id) if campaign_id else None,'p_category':category,'p_platform':platform,'p_limit':100})
        else:
            result = self.rpc(identity, "ai_koc_corpus", {"p_campaign": str(campaign_id) if campaign_id else None,
                              "p_ids": [str(k) for k in ids] if ids is not None else None, "p_limit": 100})
        if not isinstance(result, dict) or not isinstance(result.get("profiles"), list):
            raise AppError("Dữ liệu KOC chưa sẵn sàng cho phân tích.", 503)
        for item in result["profiles"]:
            readable_categories(item)
        return result

    def discovery_corpus(self, identity, scope, campaign_id=None, *, category="", platform=""):
        if not scope.candidate_ids:
            return self.corpus(identity, campaign_id, category=category, platform=platform)
        ids = list(dict.fromkeys(scope.candidate_ids))
        batches = [ids[offset:offset + 100] for offset in range(0, len(ids), 100)]
        if len(batches) == 1:
            results = [self.corpus(identity, campaign_id, batches[0])]
        else:
            with ThreadPoolExecutor(max_workers=min(2, len(batches))) as pool:
                results = list(pool.map(lambda batch: self.corpus(identity, campaign_id, batch), batches))
        profiles = [p for result in results for p in result["profiles"]]
        return {**results[0], "profiles": profiles, "total_eligible": len(profiles)}

    @staticmethod
    def recent_sample(profile):
        source = profile.get("source_metrics") or {}
        return source.get("history_fallback") is False and (source.get("er_sample_count") or 0) >= 10

    def similar_creators(self, identity, koc_id, scope):
        seed = self.corpus(identity, ids=[koc_id])
        if not seed["profiles"]:
            raise AppError("Không tìm thấy KOC trong phạm vi của bạn.", 404)
        target = seed["profiles"][0]

        def articles(profile):
            return [p for p in profile.get("posts", []) if p.get("source_url")
                    and (p.get("caption") or "").strip()][:MAX_POSTS]

        if not articles(target):
            raise AppError("Cần ít nhất một bài có nội dung và đường dẫn gốc để tìm KOC tương tự.", 422)
        corpus = self.discovery_corpus(identity, scope)
        candidates = [p for p in corpus["profiles"] if str(p["id"]) != str(koc_id) and articles(p)
                      and creator_role_signal(p)["eligible_for_default_recommendation"]
                      and (not scope.recent_only or self.recent_sample(p))]
        category = self.active_models(identity).get("content_category")
        head = load_projection(self.store.root, self.encoder, category)
        rows = []
        if candidates:
            captions = [articles(p) for p in [target, *candidates]]
            try:
                vectors = self.encoder.embeddings([post["caption"] for group in captions for post in group])
            except (ArtifactError, ImportError, OSError, RuntimeError, ValueError):
                raise AppError("Chưa thể đối chiếu nội dung trên máy chủ. Hãy thử lại sau.", 503) from None
            vectors = np.split(vectors, np.cumsum([len(group) for group in captions[:-1]]))
            means = np.stack([group.mean(axis=0) for group in vectors])
            scores = creator_scores(means[0], means[1:], head)
            for i in np.argsort(-scores, kind="stable")[:3]:
                profile = candidates[i]
                post = captions[i+1][int(np.argmax(vectors[i+1] @ means[0]))]
                rows.append({**{k: profile.get(k) for k in ("id", "display_name", "categories", "handle",
                             "platform", "follower_count", "engagement_rate", "fee_million", "source_metrics")},
                             "similarity": float(np.clip(scores[i], -1, 1)), "matches": len(captions[i+1]),
                             "example": {"text": post["caption"][:240], "url": post["source_url"]}})
        method = TOPIC_VERSION if head is not None else "multilingual_e5"
        result = {"items": rows, "method": method, "is_fit_score": False,
                  "target_post_count": len(articles(target)), "compared_count": len(candidates),
                  "corpus_truncated": corpus.get("total_eligible", 0) > len(corpus["profiles"])}
        return self.record_result(identity, "recommend", None, {}, result,
                                  {"count": len(rows), "method": method, "koc_id": str(koc_id)},
                                  as_of=corpus["as_of"], semantic=True, rules={"similar_creators": method})

    def similarities(self, query, documents):
        if not documents:
            return []
        try:
            return self.encoder.similarities(query, documents)
        except (ArtifactError, ImportError, OSError, RuntimeError, ValueError):
            raise AppError("Model tìm kiếm tiếng Việt chưa sẵn sàng. Admin cần chạy prepare-encoder trên máy chủ.", 503) from None

    def record_result(self, identity, task, campaign_id, models, result, summary, *, as_of=None, semantic=False, rules=None):
        versions = {name: model["version"] for name, model in models.items()}
        if semantic:
            encoder = self.encoder.status()
            versions["semantic_encoder"] = {"name": self.encoder.model_name, "fingerprint": encoder.get("fingerprint")}
        provenance = {"data_as_of": as_of or datetime.now(UTC).isoformat(), "model_versions": versions}
        if rules:provenance['rule_versions']=dict(rules)
        result["provenance"] = provenance
        result["event_id"] = self.rpc(identity, "ai_assistance_log", {
            "p_task": task, "p_campaign": str(campaign_id) if campaign_id else None,
            "p_models": versions, "p_summary": {**summary, "data_as_of": provenance["data_as_of"], **({'rule_versions':dict(rules)} if rules else {})},
        })
        return result

    @staticmethod
    def context(data, corpus):
        campaign = corpus.get("campaign") or {}
        brief = data.brief or campaign.get("brief") or campaign.get("objective") or ""
        if len(brief.strip()) < 5:
            raise AppError("Hãy nhập brief có ít nhất 5 ký tự để AI có ngữ cảnh tìm KOC.", 422)
        # An explicit empty selection means "Tất cả ngành hàng" even with a campaign.
        category = data.category
        if "category" not in data.model_fields_set:
            category = ((campaign.get("metadata") or {}).get("planning") or {}).get("industry") or ""
        if fold(category) == "gia dung":
            category = "Thiết bị gia dụng"
        return brief, category

    def _recommend(self, identity, data):
        corpus = self.discovery_corpus(identity, data, data.campaign_id, category=data.category, platform=data.platform)
        brief, category = self.context(data, corpus)
        # A single explicit product family can guide ordering without imposing
        # an unconfirmed filter or dropping potentially relevant multi-sector KOCs.
        preferred = extract_brief(brief)["suggested_filters"]["category"] if not category else ""
        if category and category != data.category and not data.candidate_ids:
            corpus=self.corpus(identity,data.campaign_id,category=category,platform=data.platform)
        profiles = [p for p in corpus["profiles"] if (not category or any(fold(category) == fold(label) for label in p.get("categories", []))) and (not data.platform or fold(p.get('platform',''))==fold(data.platform))]
        if data.recent_only:
            profiles = [p for p in profiles if self.recent_sample(p)]
        role_review=[p for p in profiles if not creator_role_signal(p)['eligible_for_default_recommendation']]
        profiles=[p for p in profiles if creator_role_signal(p)['eligible_for_default_recommendation']]
        profiles_before_budget = list(profiles)
        campaign = corpus.get("campaign") or {}
        campaign_budget = campaign.get("total_budget_million")
        budget_excluded = []
        budget_eligible = []
        for candidate in profiles:
            fee_share = ratio(candidate.get("fee_million"), campaign_budget)
            if fee_share is not None and fee_share > 0.40:
                budget_excluded.append({
                    "id": candidate.get("id"),
                    "display_name": candidate.get("display_name"),
                    "handle": candidate.get("handle"),
                    "fee_million": candidate.get("fee_million"),
                    "fee_share_percent": fee_share * 100,
                    "reason": "Phí tham khảo vượt 40% ngân sách chiến dịch; loại khỏi gợi ý mặc định theo quy tắc chi phí.",
                })
            else:
                budget_eligible.append(candidate)
        profiles = budget_eligible
        unknown_fees=sum(p.get('fee_million') is None for p in profiles)
        if data.max_fee_million is not None:
            profiles=[p for p in profiles if p.get('fee_million') is not None and float(p['fee_million'])<=data.max_fee_million]
        # A creator is recommendable only when at least one real, source-linked
        # post can be compared with the brief. A bio alone is not content proof.
        source_posts = {
            str(p["id"]): [post for post in (p.get("posts") or [])
                           if str(post.get("caption") or "").strip()
                           and str(post.get("source_url") or "").strip()]
            for p in profiles
        }
        usable = [p for p in profiles if source_posts.get(str(p["id"]))]
        documents = []
        locations = []
        for p in usable:
            for post in source_posts[str(p["id"])][:20]:
                documents.append(post.get("caption", ""))
                locations.append((p["id"], post))
        # Bound corpus transferred by SQL; score individual posts instead of truncating a whole creator history.
        similarities = self.similarities(brief, documents)
        evidence = {}
        for (kid, post), similarity in zip(locations, similarities):
            bounded_similarity = min(1.0, max(0.0, float(similarity)))
            evidence.setdefault(kid, []).append({"text": post.get("caption", "")[:400], "source_url": post.get("source_url"),
                                               "published_at": post.get("published_at"), "cosine": bounded_similarity})
        ranked = []
        for p in usable:
            best = sorted(evidence.get(p["id"], []), key=lambda e: -e["cosine"])[:3]
            if not best:
                continue
            cosine = float(np.mean([e["cosine"] for e in best]))
            fee_share = ratio(p.get("fee_million"), campaign_budget)
            ranked.append({"id": p["id"], "display_name": p["display_name"], "handle": p.get("handle"),
                           "categories": p.get("categories", []), "platform": p.get("platform"),
                           "follower_count": p.get("follower_count"), "fee_million": p.get("fee_million"),
                           "fee_share_percent": fee_share * 100 if fee_share is not None else None,
                           "budget_warning": fee_share > 0.25 if fee_share is not None else None,
                           "engagement_rate":p.get('engagement_rate'),"source_metrics":p.get('source_metrics'),
                           "similarity": cosine, "utility": max(0, min(100, cosine * 100)), "evidence": best,
                           "observed_posts": min(20, len(source_posts[str(p["id"])])),
                           "latest_post_at": max((str(post.get("published_at") or "") for post in source_posts[str(p["id"])]), default="") or None,
                           "explanation": f"Đã so sánh tối đa 20 bài có nguồn trong {len(source_posts[str(p['id'])])} bài đã thu thập.",
                           "model_version": self.encoder.model_name})
        if preferred:
            for row in ranked:
                row["matches_preferred_category"] = preferred in row["categories"]
                reason = (f"Hồ sơ có ngành {preferred} được nhắc trong brief. "
                          if row["matches_preferred_category"] else f"Gợi ý mở rộng ngoài ngành {preferred}. ")
                row["explanation"] = reason + row["explanation"]
        ranked.sort(key=lambda p: (not p.get("matches_preferred_category"), -p["similarity"], p["id"]))
        return {"items": ranked, "brief": brief, "category": category, "platform":data.platform,"as_of": corpus["as_of"],
                "preferred_category": preferred, "recent_only": data.recent_only,
                "brand_id": (corpus.get("campaign") or {}).get("brand_id"),
                "brand_name": (corpus.get("brand") or {}).get("name"),
                "total_in_corpus": len(corpus["profiles"]), "total_eligible": corpus.get("total_eligible", len(profiles)),
                "corpus_truncated": corpus.get("total_eligible", 0) > len(corpus["profiles"]),
                "missing_content": len(profiles) - len(usable), "unknown_fees_excluded":unknown_fees if data.max_fee_million is not None else 0,
                "budget_policy": {"campaign_budget_million": campaign_budget,
                                  "warning_share_percent": 25, "exclude_share_percent": 40,
                                  "excluded_count": len(budget_excluded),
                                  "excluded": budget_excluded},
                "content_coverage": {"eligible_profiles": len(profiles), "profiles_with_source_posts": len(usable),
                                     "profiles_without_source_posts": len(profiles) - len(usable),
                                     "source_posts_compared": sum(min(20, len(source_posts[str(p["id"])])) for p in usable),
                                     "profiles_with_known_fees": sum(p.get("fee_million") is not None for p in profiles_before_budget),
                                     "profiles_requiring_quotes": sum(p.get("fee_million") is None for p in profiles)},
                "max_fee_million":data.max_fee_million,"method": "multilingual_e5_post_retrieval",
                "score_kind": "cosine_similarity", "is_fit_score": False,
                "role_review_excluded":len(role_review),"profile_role_rule_version":PROFILE_ROLE_VERSION,
                "limitations": ["Độ tương đồng nội dung không phải xác suất thành công hay điểm Fit.",
                                "Kết quả chỉ dùng mẫu bài đã thu thập, không đại diện toàn bộ lịch sử KOC."]}

    def recommend(self, identity, data):
        result = self._recommend(identity, data)
        result["items"] = result["items"][:data.limit]
        return self.record_result(identity, "recommend", data.campaign_id, {}, result,
                                  {"count": len(result["items"])}, as_of=result["as_of"], semantic=True,
                                  rules={"brief_preference": BRIEF_VERSION} if result["preferred_category"] else None)

    def recommend_for_brand(self, identity, data):
        self.require_business(identity)
        if data.campaign_id is None:
            raise AppError("Hãy chọn chiến dịch đã gắn thương hiệu để dùng gợi ý này.", 422)
        result = self._recommend(identity, data)
        if not result.get("brand_id"):
            raise AppError("Chiến dịch hiện tại chưa gắn thương hiệu.", 422)

        profile = identity["profile"]
        try:
            with self.gateway.client(access_token=identity["access_token"]) as client:
                company_rows = client.table("companies").select("metadata").eq(
                    "id", str(profile["company_id"])
                ).limit(1).execute().data or []
                company_is_demo = bool(company_rows and str((company_rows[0].get("metadata") or {}).get("is_demo", "")).lower() == "true")
                history_campaigns = [] if company_is_demo else client.table("campaigns").select(
                    "id,name,status,metadata,updated_at"
                ).eq("company_id", str(profile["company_id"])).eq(
                    "brand_id", str(result["brand_id"])
                ).in_("status", ["completed", "analyzed", "closed"]
                ).order("updated_at", desc=True).limit(100).execute().data or []
                history_campaigns = [row for row in history_campaigns
                                     if str((row.get("metadata") or {}).get("is_demo", "")).lower() != "true"]
                campaign_ids = [str(row["id"]) for row in history_campaigns]
                memberships = []
                if campaign_ids:
                    memberships = client.table("campaign_kocs").select(
                        "id,campaign_id,koc_id,group_type"
                    ).eq("company_id", str(profile["company_id"])).in_(
                        "campaign_id", campaign_ids
                    ).limit(1000).execute().data or []
                performance_rows = []
                member_ids = [str(row.get("id")) for row in memberships if row.get("id")]
                for offset in range(0, len(member_ids), 80):
                    batch = client.table("koc_performance_results").select(
                        "campaign_koc_id,views,engagements,source,measured_from,measured_to,created_at"
                    ).eq("company_id", str(profile["company_id"])).in_(
                        "campaign_koc_id", member_ids[offset:offset + 80]
                    ).order("created_at", desc=True).limit(3000).execute().data or []
                    performance_rows.extend(batch)
        except Exception as error:  # noqa: BLE001 - history is tenant-scoped by the user's JWT and RLS.
            from ...core.errors import supabase_error
            raise supabase_error(error) from None

        history = {}
        history_campaign_names = {str(row["id"]): str(row.get("name") or "Chiến dịch") for row in history_campaigns}
        for member in memberships:
            kid = str(member.get("koc_id") or "")
            if not kid:
                continue
            counts = history.setdefault(kid, {"main_count": 0, "backup_count": 0, "risky_count": 0,
                                               "campaign_ids": set()})
            group = str(member.get("group_type") or "")
            if group in ("main", "backup", "risky"):
                counts[f"{group}_count"] += 1
                counts["campaign_ids"].add(str(member.get("campaign_id")))

        outcomes = self.brand_performance_scores(memberships, performance_rows, result["as_of"])
        measured_result_count = sum(row["result_count"] for row in outcomes.values())
        measured_koc_count = len(outcomes)

        items = result["items"]
        size = max(1, len(items) - 1)
        for index, item in enumerate(items):
            observed = history.get(str(item["id"]))
            measured = outcomes.get(str(item["id"]))
            semantic_rank = 1.0 - index / size
            if observed:
                main, backup, risky = (observed["main_count"], observed["backup_count"], observed["risky_count"])
                item["brand_history"] = {
                    "main_count": main, "backup_count": backup, "risky_count": risky,
                    "campaign_count": len(observed["campaign_ids"]),
                    "campaigns": [history_campaign_names[campaign_id]
                                  for campaign_id in sorted(observed["campaign_ids"])
                                  if campaign_id in history_campaign_names][:5],
                    "measured_campaign_count": measured["campaign_count"] if measured else 0,
                    "measured_result_count": measured["result_count"] if measured else 0,
                    "measured_performance_percentile": round(100 * measured["score"], 1) if measured else None,
                }
                item["explanation"] += f" Thương hiệu này đã chọn KOC {main} lần vào nhóm chính và {backup} lần dự phòng trong {len(observed['campaign_ids'])} chiến dịch đã kết thúc."
            else:
                item["brand_history"] = None
            # A past shortlist is not an outcome. Only source-backed per-KOC
            # campaign measurements may adjust semantic ordering, with a small
            # evidence-limited weight. Unmeasured creators keep their semantic rank.
            outcome_weight = min(0.20, 0.05 * measured["campaign_count"]) if measured else 0.0
            item["brand_rank_score"] = round(100 * ((1 - outcome_weight) * semantic_rank
                                                     + outcome_weight * measured["score"]), 1) if measured else round(100 * semantic_rank, 1)
            if measured:
                item["explanation"] += (
                    f" Kết quả đã đo có nguồn trong {measured['campaign_count']} chiến dịch cho thấy "
                    f"mức tương tác của KOC ở phân vị {round(100 * measured['score'])} trong nhóm KOC cùng chiến dịch."
                )
        if history_campaigns:
            items.sort(key=lambda item: (not item.get("matches_preferred_category"),
                                         -item["brand_rank_score"], -item["similarity"], item["id"]))
        result.update({
            "items": items[:data.limit],
            "cold_start": not bool(history_campaigns),
            "history": {"brand_id": result["brand_id"], "brand_name": result["brand_name"],
                        "campaign_count": len(history_campaigns), "membership_count": len(memberships),
                        "measured_koc_count": measured_koc_count,
                        "measured_result_count": measured_result_count,
                        "source": "same_company_completed_brand_campaign_shortlists",
                        "truncated": len(history_campaigns) >= 100 or len(memberships) >= 1000},
            "method": "semantic_rank_plus_measured_brand_outcomes_v3",
            "score_kind": "ordinal_rank_not_calibrated",
            "is_fit_score": False,
            "limitations": list(dict.fromkeys(result["limitations"] + [
                "Lựa chọn KOC trước đây chỉ giải thích lịch sử, không tự làm tăng thứ hạng.",
                "Kết quả đo chỉ điều chỉnh thứ hạng khi có nguồn khai báo, khoảng ngày hợp lệ và đối chiếu được với KOC trong cùng chiến dịch; nguồn chưa được xác minh độc lập.",
                "Phân vị hiệu suất là so sánh trong các chiến dịch đã đo; không phải xác suất thành công hay điểm Fit đã hiệu chuẩn.",
            ])),
        })
        return self.record_result(identity, "recommend", data.campaign_id, {}, result,
                                  {"mode": "brand_history", "count": len(result["items"]),
                                   "history_campaign_count": len(history_campaigns),
                                    "measured_outcome_count": measured_result_count},
                                  as_of=result["as_of"], semantic=True,
                                  rules={"brand_history_rank": "v3_source_measured_outcomes",
                                         **({"brief_preference": BRIEF_VERSION} if result["preferred_category"] else {})})

    @staticmethod
    def brand_performance_scores(memberships, performance_rows, as_of):
        """Compare source-backed KOC engagement within the same completed campaign."""
        from datetime import date

        try:
            cutoff = date.fromisoformat(str(as_of)[:10])
        except ValueError:
            return {}
        member_by_id = {str(row.get("id")): row for row in memberships if row.get("id")}
        latest = {}
        for row in performance_rows:
            member = member_by_id.get(str(row.get("campaign_koc_id") or ""))
            if not member or not str(row.get("source") or "").strip():
                continue
            try:
                start = date.fromisoformat(str(row.get("measured_from"))[:10])
                end = date.fromisoformat(str(row.get("measured_to"))[:10])
                views = row.get("views")
                engagements = row.get("engagements")
                if (end < start or end > cutoff or isinstance(views, bool) or isinstance(engagements, bool)
                        or not isinstance(views, (int, float)) or not isinstance(engagements, (int, float))
                        or not np.isfinite(views) or not np.isfinite(engagements) or views <= 0 or engagements < 0):
                    continue
            except (TypeError, ValueError):
                continue
            key = str(member["id"])
            if key not in latest:
                latest[key] = (str(member.get("campaign_id") or ""), str(member.get("koc_id") or ""),
                               float(engagements) / float(views))

        by_campaign = {}
        for campaign_id, koc_id, rate in latest.values():
            if campaign_id and koc_id:
                by_campaign.setdefault(campaign_id, {})[koc_id] = rate
        scores = {}
        for peers in by_campaign.values():
            if len(peers) < 2:
                continue
            values = list(peers.values())
            for koc_id, rate in peers.items():
                less = sum(value < rate for value in values)
                equal = sum(value == rate for value in values)
                percentile = (less + (equal - 1) / 2) / (len(values) - 1)
                item = scores.setdefault(koc_id, {"scores": [], "result_count": 0})
                item["scores"].append(percentile)
                item["result_count"] += 1
        return {koc_id: {"score": float(np.mean(value["scores"])),
                         "campaign_count": len(value["scores"]),
                         "result_count": value["result_count"]}
                for koc_id, value in scores.items()}

    def brief_filters(self,identity,data):
        self.require_business(identity)
        result=extract_brief(data.brief)
        # Caption labels are not reliable labels for campaign briefs. Keep brief
        # suggestions grounded in explicit Vietnamese phrase matches instead of
        # surfacing a cross-domain prediction as if it were a useful filter.
        result['category_model_suggestion']=None
        return self.record_result(identity,'recommend',None,{},result,
                                  {'mode':'brief_filters','category_count':len(result['category_candidates'])},
                                  rules={'brief_filters':BRIEF_VERSION})

    def optimize(self, identity, data):
        recommendation = self._recommend(identity, data)
        try:
            result = optimize_team(recommendation["items"], data.budget_million, max_count=data.max_count, min_count=data.min_count,
                                   max_fee_share=data.max_fee_share, required_categories=data.required_categories)
        except ValueError as error:
            raise AppError(str(error), 422) from None
        result.update(campaign_teams(recommendation['items'],data.budget_million,max_count=data.max_count,
            min_count=data.min_count,max_fee_share=data.max_fee_share,required_categories=data.required_categories,optimized=result))
        result["as_of"] = recommendation["as_of"]
        return self.record_result(identity, "optimize", data.campaign_id, {}, result,
                                  {"count": len(result["team"]), "feasible": result["feasible"], "budget_million": data.budget_million},
                                  as_of=result["as_of"], semantic=True,rules={'campaign_teams':TEAM_VERSION})

    def analyze(self, identity, koc_id, data):
        corpus = self.corpus(identity, data.campaign_id, [koc_id])
        if not corpus["profiles"]:
            raise AppError("Không tìm thấy hồ sơ KOC trong phạm vi của bạn.", 404)
        profile = corpus["profiles"][0]
        brief, category = self.context(data, corpus)
        models = self.active_models(identity)
        posts = profile.get("posts", [])
        comments = [c for c in profile.get("comments", []) if c.get("text")]
        texts = [p["caption"] for p in posts]
        predictions = self.store.predict("content_category", models["content_category"]["version"], texts) if "content_category" in models else []
        sentiments = self.store.predict("sentiment", models["sentiment"]["version"], [c["text"] for c in comments]) if "sentiment" in models else []
        distribution = Counter(p["label"] for p in predictions)
        content_pillars = [{"label": label, "post_count": amount,
                            "share_percent": round(100 * amount / len(predictions), 1)}
                           for label, amount in distribution.most_common()]
        trend_by_month = {}
        for post, prediction in zip(posts, predictions):
            published = str(post.get("published_at") or "")
            month = published[:7]
            if len(month) != 7 or month[4] != "-" or not month[:4].isdigit() or not month[5:].isdigit():
                continue
            row = trend_by_month.setdefault(month, {"month": month, "post_count": 0, "pillars": Counter()})
            row["post_count"] += 1
            row["pillars"][prediction["label"]] += 1
        content_trend = [{"month": month, "post_count": row["post_count"],
                          "pillars": [{"label": label, "post_count": amount}
                                      for label, amount in row["pillars"].most_common()]}
                         for month, row in sorted(trend_by_month.items())]
        labels = profile.get("categories") or []
        target_category = category or (labels[0] if len(labels) == 1 else "")
        supported_labels = set(predictions[0]['probabilities']) if predictions else set()
        unsupported_target = bool(target_category and supported_labels and fold(target_category) not in {fold(label) for label in supported_labels})
        consistency = (sum(fold(p["label"]) == fold(target_category) for p in predictions) / len(predictions)) if predictions and target_category and not unsupported_target else None
        sentiment_counts = Counter(p["label"] for p in sentiments)
        count = len(sentiments)
        positive = sentiment_counts["positive"] / count if count else None
        negative = sentiment_counts["negative"] / count if count else None
        scmt = (positive - negative + 1) / 2 if count else None
        duplicate_ratio = 1 - len({normalize_text(t) for t in texts}) / len(texts) if texts else None
        similarities = self.similarities(brief, texts) if texts else []
        sim = min(1, max(0, float(np.mean(sorted(similarities, reverse=True)[:3])))) if similarities else None
        # Keep the existing formula and missing-factor policy; expose sampled scope explicitly.
        inputs = self.rpc(identity, "koc_metric_inputs", {"p_koc": str(koc_id), "p_campaign": str(data.campaign_id) if data.campaign_id else None})
        profile_workspace = self.rpc(identity, "koc_profile_workspace", {
            "p_koc": str(koc_id), "p_campaign": str(data.campaign_id) if data.campaign_id else None,
        }) or {}
        from ..metrics import koc_metric_workspace
        metrics = koc_metric_workspace(inputs)
        pp = passion_point(sim, consistency, scmt)
        ces = content_creation_score(metrics["components"]["quality_percentile"],
                                     positive, negative, duplicate_ratio, metrics["components"]["activity"])
        scores = {**metrics["scores"], "pp": pp, "ces": ces}
        forecast = self.forecast_inputs(inputs, models)
        scores["pf"] = forecast.get("pf")
        fit = fit_score(scores, inputs.get("goal_type"))
        af_reason = (None if scores["af"] is not None else
                     "Cần số liệu bài viết và ít nhất hai hồ sơ có AF trong cùng nhóm để tính phân vị."
                     if metrics["sample"].get("af_raw") is not None else
                     "Chưa đủ lượt xem, tương tác và follower có nguồn để tính AF.")
        pp_reasons = []
        if sim is None:
            pp_reasons.append("cần bài đăng có nguồn để đối chiếu brief")
        if unsupported_target:
            pp_reasons.append("ngành mục tiêu nằm ngoài bộ nhãn model")
        if not target_category:
            pp_reasons.append("cần chọn ngành mục tiêu để đối chiếu nội dung")
        if count == 0:
            pp_reasons.append("cần bình luận đã thu thập")
        score_reasons = {
            "af": af_reason,
            "pp": None if pp is not None else "Chưa thể tính PP: " + "; ".join(pp_reasons or ["thiếu thành phần đầu vào"]) + ".",
            "ces": None if ces is not None else ("Chưa đủ mẫu ER để so sánh trong nhóm." if metrics["components"].get("quality_percentile") is None else "Chưa đủ bình luận hoặc lịch sử hoạt động để tính CES."),
            "pf": None if scores["pf"] is not None else forecast.get("message", "Chưa đủ dữ liệu chiến dịch để tính PF."),
            "fit": None if fit["fit"] is not None else "Chưa thể tính Fit vì còn thiếu: " + ", ".join(key.upper() for key in ("af", "pp", "ces", "pf") if scores.get(key) is None) + ".",
        }
        post_observed_at = [str(p.get("observed_at")) for p in posts if p.get("observed_at")]
        comment_source_count = sum(bool(c.get("source_url")) for c in comments)
        fit_reference=fit_reference_score(scores,fit)
        metrics.update({"scores": {**scores, "fit": fit["fit"]}, "fit_policy": fit,
                        "fit_reference": fit_reference,
                        "ai_scope": "observed_content_sample", "history_complete": False})
        evidence = sorted(zip(posts, similarities), key=lambda x: -x[1])[:3]
        content_risk_result = content_risks(posts, profile.get('comments', []),
                                            forbidden_terms=(corpus.get('brand') or {}).get('avoid_keywords') or [])
        observations = profile_workspace.get('profile_observations') or []
        snapshots = sorted((row for row in observations if row.get('follower_count') is not None
                            and str(row.get('follower_count')).isdigit()), key=lambda row: row.get('observed_at') or '')
        if len(snapshots) >= 2:
            previous, latest = snapshots[-2], snapshots[-1]
            days = (datetime.fromisoformat(str(latest['observed_at']).replace('Z', '+00:00')) -
                    datetime.fromisoformat(str(previous['observed_at']).replace('Z', '+00:00'))).total_seconds() / 86400
            old_count, new_count = int(previous['follower_count']), int(latest['follower_count'])
            growth_percent = 100 * (new_count - old_count) / old_count if old_count > 0 else None
            if 0 < days <= 30 and growth_percent is not None and growth_percent >= 50:
                content_risk_result['flags'].append({
                    'type': 'rapid_follower_change', 'severity': 'review',
                    'message': f'Số người theo dõi tăng {growth_percent:.1f}% trong {days:.1f} ngày. Hãy đối chiếu nguồn và bối cảnh trước khi đánh giá.',
                    'value_percent': growth_percent, 'sample_count': 2, 'is_fraud_conclusion': False,
                    'evidence': [{'text': f"{int(row['follower_count']):,} người theo dõi ghi nhận lúc {row.get('observed_at')}",
                                  'source_url': row.get('source_url')} for row in (previous, latest)],
                })
        result = {"profile": {k: profile.get(k) for k in ("id", "display_name", "handle", "categories")},
                  "as_of": corpus["as_of"], "metrics": metrics, "target_category": target_category,
                  "category_distribution": dict(distribution), "category_predictions": [{"post_key": post["post_key"], "source_url": post["source_url"], **prediction} for post, prediction in zip(posts, predictions)],
                  "content_pillars": content_pillars, "content_trend": content_trend,
                  "sentiment": {"sample_count": count, "counts": dict(sentiment_counts), "positive_rate": positive, "negative_rate": negative,
                                "score": scmt, "scope": "collected_comments", "model_version": models.get("sentiment", {}).get("version")},
                  "components": {"similarity": sim, "consistency": consistency, "duplicate_ratio": duplicate_ratio, "observed_posts": len(posts),
                                 'unsupported_target_category': unsupported_target, 'supported_categories': sorted(supported_labels)},
                  "data_coverage": {"as_of": corpus["as_of"], "posts_observed": len(posts),
                                    "posts_with_source": sum(bool(p.get("source_url")) for p in posts),
                                    "latest_post_observed_at": max(post_observed_at, default=None),
                                    "comments_with_text": len(comments), "comments_with_source": comment_source_count,
                                    "er_sample_count": metrics["sample"].get("public_er_sample_count", 0),
                                    "af_sample_count": metrics["sample"].get("af_sample_count", 0),
                                    "metric_window_days": metrics.get("window_days"),
                                    "history_fallback": metrics.get("history_fallback", False)},
                  "score_reasons": score_reasons,
                  "forecast": forecast,
                  "purchase_signals": comment_signals(profile.get('comments',[])),
                  "content_risks": content_risk_result,
                  "evidence": [{"text": p["caption"][:400], "source_url": p["source_url"], "similarity": score} for p, score in evidence],
                  "models": {task: {"version": m["version"], "quality_tier": m["manifest"].get("quality_tier", "pilot")} for task, m in models.items()},
                  "limitations": ["PP/CES ở đây tính trên mẫu quan sát; chưa chứng minh bao phủ đầy đủ 12 tháng.",
                                   "Cảm xúc chung của bình luận không đo riêng thái độ với thương hiệu."] +
                                  (["Chưa có model dự báo ER được nghiệm thu nên PF và Fit còn thiếu khi chưa đủ đầu vào."] if 'er_forecast' not in models else models['er_forecast']['manifest'].get('limitations', []))}
        for task in ('content_category', 'sentiment'):
            result['limitations'].extend(models.get(task, {}).get('manifest', {}).get('limitations', []))
        result['limitations'] = list(dict.fromkeys(result['limitations']))
        if unsupported_target:
            result['limitations'].insert(0, 'Ngành mục tiêu ngoài bộ nhãn model; Cons và PP được giữ thiếu, không xem dự đoán lớp gần nhất là nhãn đúng.')
        return self.record_result(identity, "analyze_koc", data.campaign_id, models, result,
                                  {"koc_id": str(koc_id), "posts": len(posts), "comments": count,'risk_flag_count':len(result['content_risks']['flags'])},
                                  as_of=corpus["as_of"], semantic=bool(texts),rules={'purchase_signals':SIGNAL_VERSION,'content_risks':RISK_VERSION,'profile_growth':'rapid_follower_change_v1'})

    @staticmethod
    def historical_features(member, as_of, *, include_sources=False):
        from packages.ai_core.forecasting import instant
        now = instant(as_of)
        posts = []
        seen = set()
        for post in sorted(member.get('posts', []), key=lambda p: p['observed_at'], reverse=True):
            if post['post_key'] in seen:
                continue
            seen.add(post['post_key'])
            age = (now - instant(post['published_at'])).total_seconds() / 86400
            values = [post.get(k) for k in ('views', 'likes', 'comments', 'shares', 'saves')]
            if not 0 <= age <= 90 or instant(post['observed_at']) > now or any(v is None or isinstance(v, bool) or v < 0 for v in values) or values[0] <= 0:
                continue
            posts.append((post, values, age))
        posts.sort(key=lambda item: item[0]['published_at'], reverse=True)
        posts = posts[:20]
        if len(posts) < 10:
            return None
        result={'historical_er_percent': median(100 * sum(v[1:]) / v[0] for _, v, _ in posts),
                'historical_views_median': median(v[0] for _, v, _ in posts),
                'historical_post_count': len(posts), 'last_post_age_days': min(age for _, _, age in posts)}
        if include_sources:result['source_post_ids']=[str(post['post_key']) for post,_,_ in posts]
        return result

    @staticmethod
    def historical_er_reference(member, as_of):
        """Return a sourced ER baseline, falling back to the latest recorded history."""
        from packages.ai_core.forecasting import instant
        now = instant(as_of)
        latest = {}
        for post in member.get('posts', []):
            key = post.get('post_key')
            if not key or post.get('is_demo') is True or not str(post.get('source') or '').strip():
                continue
            try:
                published = instant(post.get('published_at'))
                observed = instant(post.get('observed_at'))
            except (TypeError, ValueError):
                continue
            age = (now - published).total_seconds() / 86400
            if age < 0 or observed < published or observed > now:
                continue
            values = [post.get(name) for name in ('views', 'likes', 'comments', 'shares')]
            if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value) or value < 0 for value in values):
                continue
            if values[0] <= 0:
                continue
            prior = latest.get(str(key))
            if prior is None or observed > prior['observed']:
                latest[str(key)] = {
                    'published': published, 'observed': observed, 'age': age,
                    'views': values[0], 'engagements': sum(values[1:]),
                }
        recent = [post for post in latest.values() if post['age'] <= 90]
        fallback = len(recent) < 10
        sample = sorted(
            latest.values() if fallback else recent,
            key=lambda post: post['published'], reverse=True,
        )[:20]
        if not sample:
            return None
        result = {
            'historical_er_percent': median(100 * post['engagements'] / post['views'] for post in sample),
            'historical_views_median': median(post['views'] for post in sample),
            'historical_engagements_median': median(post['engagements'] for post in sample),
            'historical_post_count': len(sample),
            'recent_er_posts_90d': len(recent),
            'history_fallback': fallback,
            'window_days': None if fallback else 90,
        }
        # Show an observed middle range only when the creator has enough valid
        # posts; these are historical quartiles, not a prediction interval.
        if len(sample) >= 5:
            for key, field in (("views", "historical_views"),
                               ("engagements", "historical_engagements")):
                low, high = np.quantile([post[key] for post in sample], [0.25, 0.75])
                result[f"{field}_p25"] = float(low)
                result[f"{field}_p75"] = float(high)
        return result

    def forecast_inputs(self, inputs, models):
        members = inputs['members']
        if 'er_forecast' not in models:
            member = next((row for row in members if row['id'] == inputs['koc_id']), None)
            reference = self.historical_er_reference(member or {}, inputs['as_of'])
            if reference is None:
                return {'state': 'insufficient_history', 'pf': None,
                        'message': 'Chưa có bài viết đủ số liệu và nguồn để tính ER tham khảo.'}
            return {'state': 'historical_baseline', 'pf': None, **reference,
                    'message': 'ER tính từ bài viết đã ghi nhận để tham khảo. Chưa có đủ kết quả chiến dịch tương tự để dự đoán lượt xem, đơn hàng hay doanh thu.'}
        features = {member['id']: self.historical_features(member, inputs['as_of']) for member in members}
        own = features.get(inputs['koc_id'])
        if own is None:
            member = next((row for row in members if row['id'] == inputs['koc_id']), None)
            reference = self.historical_er_reference(member or {}, inputs['as_of'])
            return {'state': 'insufficient_history', 'pf': None, **(reference or {}),
                    'message': 'Chưa đủ 10 bài có đủ số liệu trong 90 ngày để dự báo ER.'}
        version = models['er_forecast']['version']
        predictions = {kid: self.store.forecast(version, value) for kid, value in features.items() if value is not None}
        result = predictions[inputs['koc_id']]
        result.update(state='model_forecast', historical_er_percent=own['historical_er_percent'],
                      historical_post_count=own['historical_post_count'],
                      recent_er_posts_90d=own['historical_post_count'],
                      history_fallback=False, window_days=90,
                      pf=percentile_rank(result['predicted_er_percent'], [p['predicted_er_percent'] for p in predictions.values()]),
                      reference_count=len(predictions), message='Dự báo ER theo lịch sử, chưa đo riêng tác động của brief.')
        return result

    @staticmethod
    def forecast_coverage(shortlist_count, items, *, truncated=False):
        """Summarize what the current shortlist can support without filling gaps."""
        historical = sum(
            row.get('historical_er_percent') is not None
            for row in items
        )
        return {
            'shortlist_count': int(shortlist_count),
            'profiles_processed': len(items),
            'historical_er_reference_count': historical,
            'er_model_prediction_count': sum(row.get('state') == 'model_forecast' for row in items),
            'viral_ranked_count': sum(row.get('viral_momentum', {}).get('state') == 'ranked_pilot' for row in items),
            'insufficient_history_count': sum(row.get('state') == 'insufficient_history' for row in items),
            'not_processed_count': max(0, int(shortlist_count) - len(items)),
            'truncated': bool(truncated),
        }

    def forecast_campaign(self, identity, campaign_id):
        self.require_business(identity)
        from .campaigns import CampaignService
        directory = CampaignService(self.gateway).call(identity, 'manual_workspace', {'p_campaign': str(campaign_id)})
        shortlist = {str(row['koc_id']) for row in directory.get('kocs', [])}
        corpus = self.corpus(identity, campaign_id, sorted(shortlist)[:100])
        models = self.active_models(identity)
        momentum_model = None
        momentum_version = None
        if 'viral_momentum' in models:
            momentum_version = models['viral_momentum']['version']
            _, momentum_model = self.store.get('viral_momentum', momentum_version)
        profiles = corpus['profiles']
        # Campaign list is constrained to actual shortlist members, not every global creator.
        result = [];monitoring_rows=[]
        for profile in profiles:
            if profile['id'] not in shortlist:
                continue
            inputs = self.rpc(identity, 'koc_metric_inputs', {'p_koc': profile['id'], 'p_campaign': str(campaign_id)})
            forecast=self.forecast_inputs(inputs, models)
            momentum = self.viral_momentum_profile(profile, inputs, momentum_model, momentum_version)
            result.append({'id': profile['id'], 'display_name': profile['display_name'],
                           'follower_count': profile.get('follower_count'), 'viral_momentum': momentum, **forecast})
            if self.monitoring and forecast.get('state')=='model_forecast':
                member=next((row for row in inputs['members'] if row['id']==inputs['koc_id']),None)
                features=self.historical_features(member,inputs['as_of'],include_sources=True) if member else None
                if features:
                    # Freeze the measured inputs and source IDs before any Actual
                    # exists. No caption text or demographic guesses are added.
                    monitoring_rows.append({'koc_id':profile['id'],'model_id':models['er_forecast']['id'],
                        'prediction':forecast['predicted_er_percent'],'lower':forecast['lower_er_percent'],
                        'upper':forecast['upper_er_percent'],'features_as_of':inputs['as_of'],'features':features})
        ranked = [row for row in result if row['viral_momentum'].get('state') == 'ranked_pilot']
        ranked.sort(key=lambda row: (-row['viral_momentum']['score'], row['id']))
        compared = len(ranked)
        for rank, row in enumerate(ranked, 1):
            row['viral_momentum'].update(rank=rank, compared_count=compared)
        coverage = self.forecast_coverage(len(shortlist), result, truncated=len(shortlist) > 100)
        answer = {'items': result, 'truncated': len(shortlist) > 100,
                'coverage': coverage,
                'viral_momentum_model': momentum_version,
                'message': 'ER lịch sử là mốc tham khảo từ bài có nguồn; chỉ hiện dự báo ER khi model đã qua kiểm định và KOC có đủ dữ liệu đầu vào. Chưa dự báo đơn hàng, doanh thu hoặc ROAS.'}
        answer=self.record_result(identity, 'forecast', campaign_id, {k:v for k,v in models.items() if k in ('er_forecast','viral_momentum')},
                                  answer, {'count':len(result), **coverage}, as_of=corpus['as_of'])
        if self.monitoring:
            answer['monitoring_snapshot']=self.monitoring.capture(identity,answer['event_id'],directory['campaign'],monitoring_rows)
        return answer

    @staticmethod
    def viral_momentum_profile(profile, inputs, model, version):
        """Rank a KOC using complete source-backed post snapshots only."""
        if model is None or not version:
            return {'state': 'model_not_active', 'sample_count': 0,
                    'message': 'Model xếp hạng xu hướng chưa được kích hoạt.'}
        member = next((row for row in inputs.get('members', []) if str(row.get('id')) == str(profile.get('id'))), None)
        if not member:
            return {'state': 'insufficient_history', 'sample_count': 0,
                    'message': 'Chưa có dữ liệu bài viết để xếp hạng xu hướng.'}
        captions = {str(post.get('post_key')): post.get('caption') or '' for post in profile.get('posts', [])}
        scores = []
        for post in member.get('posts', []):
            features = features_for_post(post, captions.get(str(post.get('post_key')), ''),
                                         profile.get('categories') or (), member.get('follower_count'))
            if features is not None:
                scores.append(model.predict(features))
        if not scores:
            return {'state': 'insufficient_history', 'sample_count': 0,
                    'message': 'Chưa có bài gần đây đủ nguồn và đủ lượt xem, thích, bình luận, chia sẻ, lưu cùng follower để xếp hạng.'}
        return {'state': 'ranked_pilot', 'score': float(median(scores)),
                'sample_count': len(scores), 'model_version': version,
                'horizon_hours': [18, 30], 'calibrated': False,
                'message': 'Xếp hạng pilot theo đặc trưng bài đã ghi nhận; không phải xác suất viral hoặc cam kết tăng lượt xem.'}

    def check_content(self, identity, data):
        corpus = self.corpus(identity, data.campaign_id, [])
        brand = corpus.get("brand") or {}
        result = content_checks(data.text, required_terms=data.required_terms, forbidden_terms=brand.get("avoid_keywords") or [],
                                disclosure=(brand.get("brand_rules") or {}).get("required_disclosure") or "#QuangCao",
                                require_disclosure=(corpus.get('policies') or {}).get('require_disclosure', True))
        models = self.active_models(identity)
        result["category"] = self.store.predict("content_category", models["content_category"]["version"], [data.text])[0] if "content_category" in models else None
        result["sentiment"] = self.store.predict("sentiment", models["sentiment"]["version"], [data.text])[0] if "sentiment" in models else None
        brief = (corpus.get("campaign") or {}).get("brief")
        if brief:result['flags'].extend(unsupported_claim_flags(data.text,brief))
        if result['flags']:result['result']='needs_review'
        result["brief_similarity"] = self.similarities(brief, [data.text])[0] if brief else None
        return self.record_result(identity, "content_check", data.campaign_id,
                                  {k:v for k,v in models.items() if k in ('content_category','sentiment')}, result,
                                  {"flag_count": len(result["flags"]), "characters": len(data.text)},
                                  as_of=corpus['as_of'], semantic=bool(brief))

    def brief(self, identity, campaign_id):
        corpus = self.corpus(identity, campaign_id, [])
        brand = corpus.get("brand") or {}
        return draft_brief(corpus["campaign"], brand_name=brand.get("name", ""), disclosure=(brand.get("brand_rules") or {}).get("required_disclosure") or "#QuangCao", avoid_terms=brand.get("avoid_keywords") or [])

    def generate_content(self,identity,data):
        corpus=self.corpus(identity,data.campaign_id,[data.koc_id] if data.koc_id else [])
        campaign=corpus.get('campaign') or {};brand=corpus.get('brand') or {}
        if not campaign.get('brief') or len(campaign['brief'].strip())<5:
            raise AppError('Hãy bổ sung brief chiến dịch trước để AI có thông tin viết nội dung.',422)
        if self.writer is None or not self.writer.status()['ready']:
            raise AppError('Trợ lý viết nội dung chưa sẵn sàng trên máy chủ. Vui lòng thử lại sau.',503)
        if not self.writer.status().get('loaded',True):
            self.writer.warm()
            raise AppError('Trợ lý đang khởi động cho lượt dùng đầu tiên. Bạn đợi một chút rồi thử lại nhé.',503)
        scene_duration_seconds=None
        if data.scene_number is not None:
            if data.kind!='video_script' or not data.shotlist_text.strip():
                raise AppError('Chỉ có thể viết lại một cảnh trong Shotlist video đang mở.',422)
            current_quality=shotlist_quality(data.shotlist_text,data.duration_seconds)
            if current_quality['state']!='complete':
                raise AppError('Hãy hoàn thiện đủ ba cảnh và tổng thời lượng trước khi viết lại riêng một cảnh.',422)
            scene=next((row for row in shotlist_scenes(data.shotlist_text) if row['number']==data.scene_number),None)
            durations=re.findall(r'(?im)^\s*Thời lượng\s*:\s*(\d+)\s*giây\b',scene['text']) if scene else []
            if not scene or len(durations)!=1:
                raise AppError('Không xác định được thời lượng của cảnh cần viết lại.',422)
            scene_duration_seconds=int(durations[0])
        creator=None;creator_reference=None
        if data.koc_id:
            profile=next((row for row in corpus.get('profiles',[]) if str(row.get('id'))==str(data.koc_id)),None)
            if profile is None:raise AppError('Không tìm thấy hồ sơ KOC trong phạm vi chiến dịch của bạn.',404)
            source_posts=sorted((post for post in profile.get('posts',[])
                if str(post.get('caption') or '').strip() and str(post.get('source_url') or '').strip()),
                key=lambda post:str(post.get('published_at') or ''),reverse=True)[:3]
            if not source_posts:
                raise AppError('Hồ sơ này chưa có bài công khai kèm đường dẫn để cá nhân hóa Shotlist.',422)
            creator={'display_name':profile.get('display_name'),'handle':profile.get('handle'),
                'platform':profile.get('platform'),'categories':profile.get('categories') or [],
                'sample_captions':[post.get('caption','')[:260] for post in source_posts]}
            creator_reference={'id':str(data.koc_id),'display_name':profile.get('display_name'),
                'handle':profile.get('handle'),'platform':profile.get('platform'),
                'categories':profile.get('categories') or [],
                'evidence':[{'source_url':post.get('source_url'),'published_at':post.get('published_at')} for post in source_posts]}
        try:
            result=self.writer.generate(campaign,brand,data,creator=creator,
                scene_number=data.scene_number,scene_duration_seconds=scene_duration_seconds,
                shotlist_context=data.shotlist_text if data.scene_number is not None else '')
            if data.scene_number is not None:
                result['text']=replace_shotlist_scene(data.shotlist_text,data.scene_number,result['text'])
        except BlockingIOError:raise AppError('AI đang viết một bản nháp khác. Bạn thử lại sau một chút nhé.',429) from None
        except (ImportError,OSError,RuntimeError,ValueError):
            raise AppError('Chưa tạo được bản nháp nội dung. Hãy thử yêu cầu ngắn hơn.',503) from None
        if data.kind=='video_script':
            result['shotlist_quality']=shotlist_quality(result['text'],data.duration_seconds)
            result['possibly_incomplete']=bool(result.get('possibly_incomplete')) or result['shotlist_quality']['state']!='complete'
        checks=content_checks(result['text'],required_terms=data.required_terms,forbidden_terms=brand.get('avoid_keywords') or [],
            disclosure=(brand.get('brand_rules') or {}).get('required_disclosure') or '#QuangCao',require_disclosure=True)
        checks['flags'].extend(unsupported_claim_flags(result['text'],campaign['brief']+'\n'+data.instruction))
        if checks['flags']:checks['result']='needs_review'
        result.update(campaign_id=str(data.campaign_id),source_campaign_id=str(data.campaign_id),
            title=('Shotlist video' if data.kind=='video_script' else 'Caption')+' — '+campaign['name'],
            checks=checks,creator_reference=creator_reference,
            automatically_persisted=False,requires_review=True)
        return self.record_result(identity,'content_check',data.campaign_id,{'content_writer':{'version':result['revision']}},result,
            {'mode':'generate_draft','kind':data.kind,'characters':len(result['text']),
             'koc_id':str(data.koc_id) if data.koc_id else None,'source_posts_used':len(creator_reference['evidence']) if creator_reference else 0,
             'scene_number':data.scene_number},as_of=corpus['as_of'],
            rules={'content_writer_prompt':result['prompt_version']})

    def memory(self, identity, question):
        self.require_business(identity)
        documents = self.rpc(identity, "ai_memory_documents", {})
        texts = ["\n".join([d["name"], d.get("brief") or ""]) for d in documents]
        similarities = self.similarities(question, texts)
        ranked = sorted(zip(documents, similarities), key=lambda item: -item[1])[:5]
        sources = [{"id": d["id"], "title": d["name"], "url": d["url"], "excerpt": (d.get("brief") or "Chưa có brief.")[:700],
                    "similarity": sim, "measured_results": d.get("results", []), "is_demo": d.get('is_demo', False)} for d, sim in ranked]
        result = {"sources": sources, "method": "tenant_scoped_semantic_retrieval", "generated_answer": False,
                "message": "Các chiến dịch gần câu hỏi nhất; đối chiếu trích đoạn và số liệu có nguồn bên dưới." if sources else "Doanh nghiệp chưa có chiến dịch để truy hồi."}
        return self.record_result(identity, "memory", None, {}, result, {"source_count":len(sources)}, semantic=True)

    def campaign_report(self,identity,campaign_id):
        self.require_business(identity)
        from .campaigns import CampaignService
        workspace=CampaignService(self.gateway).call(identity,'manual_workspace',{'p_campaign':str(campaign_id)})
        result=summarize_campaign(workspace,today=datetime.now(UTC).date())
        return self.record_result(identity,'memory',campaign_id,{},result,
                                  {'mode':'campaign_report','source_count':len(result['evidence'])},
                                  rules={'campaign_report':REPORT_VERSION})

    def decision_report(self,identity,data):
        self.require_business(identity)
        from .campaigns import CampaignService
        workspace=CampaignService(self.gateway).call(identity,'manual_workspace',{'p_campaign':str(data.campaign_id)})
        result=summarize_decision(workspace,data.section)
        return self.record_result(identity,'memory',data.campaign_id,{},result,
                                  {'mode':'decision_summary','section':data.section,'source_count':len(result['evidence'])},
                                  rules={'decision_summary':DECISION_VERSION})
