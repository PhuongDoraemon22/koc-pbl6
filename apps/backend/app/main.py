import secrets
import time
from asyncio import to_thread
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .api.ai import router as ai_router
from .api.ai_retraining import router as ai_retraining_router
from .api.ai_monitoring import router as ai_monitoring_router
from .api.ai_datasets import router as ai_dataset_router
from .api.koc_collections import router as koc_collection_router
from .api.koc_discovery import router as koc_discovery_router
from .api.koc_imports import router as koc_import_router
from .api.koc_scans import router as koc_scan_router
from .api.routes import current_identity, router
from .core.assets import asset_url
from .core.config import ROOT, WEB_ROOT, Settings
from .core.errors import AppError
from .core.security import CSRF_COOKIE, RateLimiter, SessionStore
from .modules.auth.service import AuthService
from .modules.dashboard.service import ROLE_LABELS, DashboardService
from .modules.members.service import MembersService
from .modules.studio.ai_datasets import AIDatasetService
from .modules.studio.ai import AIAssistanceService
from .modules.studio.retraining import RetrainingService
from .modules.studio.monitoring import MonitoringService,MonitoringRunner
from .modules.studio.campaigns import CampaignService
from .modules.studio.koc_collections import KocCollectionService
from .modules.studio.koc_imports import KocImportService
from .modules.studio.koc_scans import KocDiscoveryService, KocScanService
from .modules.studio.kocs import KocService
from .modules.studio.operations import OperationsService
from .modules.studio.service import StudioService
from .modules.studio.workbench import WorkbenchService
from .services.apify import ApifyProvider
from .services.supabase import SupabaseGateway
from .workers.koc_collections import CollectionWorker, CollectionWorkerRunner


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = app.state.settings
    writer=getattr(app.state.ai,'writer',None)
    if settings.configured and writer is not None and writer.status()['ready']:writer.warm()
    if settings.configured and settings.ai_monitoring_worker_enabled:
        app.state.ai_monitoring_runner=MonitoringRunner(app.state.monitoring)
        app.state.ai_monitoring_runner.start()
    provider = app.state.koc_collections.provider
    if settings.apify_collection_worker_enabled and settings.configured and provider.enabled:
        app.state.koc_collection_runner = CollectionWorkerRunner(
            CollectionWorker(app.state.koc_collections.gateway, provider)
        )
        app.state.koc_collection_runner.start()
    try:
        yield
    finally:
        writer=getattr(app.state.ai,'writer',None)
        if writer is not None and hasattr(writer,'stop'):await to_thread(writer.stop)
        if app.state.ai_monitoring_runner is not None:
            await to_thread(app.state.ai_monitoring_runner.stop)
        if app.state.koc_collection_runner is not None:
            await to_thread(app.state.koc_collection_runner.stop)


def create_app(settings: Settings | None = None):
    settings = settings or Settings.load()
    app = FastAPI(title="KOC.AI", docs_url="/api/docs", redoc_url=None, lifespan=lifespan)
    app.state.koc_collection_runner = None
    app.state.ai_monitoring_runner = None
    app.state.settings = settings
    app.state.started_at = time.monotonic()
    app.state.gateway = SupabaseGateway(settings)
    app.state.auth = AuthService(app.state.gateway)
    app.state.dashboard = DashboardService(app.state.gateway)
    app.state.members = MembersService(app.state.gateway)
    app.state.studio = StudioService(app.state.gateway)
    app.state.workbench = WorkbenchService(app.state.gateway)
    app.state.campaign_workflows = CampaignService(app.state.gateway)
    app.state.operations = OperationsService(app.state.gateway)
    app.state.ai_datasets = AIDatasetService(app.state.gateway)
    from packages.ai_core.runtime import ModelStore, SemanticEncoder
    encoder = SemanticEncoder(ROOT / settings.ai_encoder_dir, enabled=settings.ai_embedding_enabled)
    app.state.ai = AIAssistanceService(app.state.gateway, ModelStore(ROOT / settings.model_registry_dir, encoder), encoder)
    from packages.ai_core.content_writer import LocalContentWriter
    app.state.ai.writer=LocalContentWriter(ROOT/settings.model_registry_dir/'writer/local')
    app.state.retraining = RetrainingService(app.state.gateway,app.state.ai)
    app.state.monitoring=MonitoringService(app.state.gateway)
    app.state.ai.monitoring=app.state.monitoring
    app.state.kocs = KocService(app.state.gateway)
    app.state.koc_imports = KocImportService(app.state.gateway)
    app.state.koc_scans = KocScanService(app.state.gateway, ApifyProvider(settings))
    app.state.koc_discovery = KocDiscoveryService(app.state.gateway, app.state.koc_scans.provider)
    app.state.koc_collections = KocCollectionService(app.state.gateway, app.state.koc_scans.provider)
    app.state.sessions = SessionStore(settings)
    app.state.limiter = RateLimiter()
    templates = Jinja2Templates(directory=str(WEB_ROOT / "templates"))
    templates.env.globals["asset_url"] = asset_url
    app.mount("/static", StaticFiles(directory=str(WEB_ROOT / "static")), name="static")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver",
                                                           urlsplit(settings.public_url).hostname or "localhost", *settings.allowed_hosts])

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        upload_limit=(450 if request.url.path=='/api/v1/ai/models/import-gpu' else 22)*1024*1024
        if request.headers.get("content-length", "0").isdigit() and int(request.headers.get("content-length", "0")) > upload_limit:
            return JSONResponse({"message": f"Yêu cầu tải lên vượt giới hạn {upload_limit//1024//1024} MB."}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-cache" if request.url.path.startswith("/static/") else "no-store"
        if not request.cookies.get(CSRF_COOKIE):
            response.set_cookie(CSRF_COOKIE, secrets.token_urlsafe(32), secure=settings.cookie_secure,
                                samesite="lax", path="/")
        if getattr(request.state, "refreshed_session", None):
            app.state.sessions.write(response, request.state.refreshed_session)
        return response

    @app.exception_handler(AppError)
    async def app_error(request: Request, error: AppError):
        response = JSONResponse({"message": error.message}, status_code=error.status_code)
        if error.status_code == 401:
            app.state.sessions.clear(response)
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        return JSONResponse({"message": "Thông tin chưa hợp lệ. Hãy kiểm tra các trường đã nhập."}, status_code=422)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception):
        return JSONResponse({"message": "Có lỗi khi xử lý yêu cầu. Vui lòng thử lại sau."}, status_code=500)

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        return templates.TemplateResponse(request=request, name="home.html", context={"title": "KOC.AI"})

    @app.get("/auth/{page}", response_class=HTMLResponse)
    def auth_page(request: Request, page: str):
        if page not in {"login", "register", "activate"}:
            return RedirectResponse("/auth/login", status_code=303)
        titles = {"login": "Đăng nhập", "register": "Đăng ký doanh nghiệp", "activate": "Kích hoạt tài khoản"}
        return templates.TemplateResponse(request=request, name=f"auth/{page}.html", context={"title": titles[page]})

    @app.get("/app", response_class=HTMLResponse)
    def workspace(request: Request):
        try:
            identity = current_identity(request)
        except AppError as error:
            if error.status_code != 401:
                return templates.TemplateResponse(request=request, name="auth/error.html",
                                                  context={"title": "Tài khoản", "message": error.message}, status_code=error.status_code)
            response = RedirectResponse("/auth/login", status_code=303)
            app.state.sessions.clear(response)
            return response
        return templates.TemplateResponse(request=request, name="workspace.html", context={
            "title": "Không gian làm việc", "profile": identity["profile"],
            "role_label": ROLE_LABELS.get(identity["profile"]["role"], "Marketing"),
        })

    app.include_router(router)
    app.include_router(koc_import_router)
    app.include_router(koc_scan_router)
    app.include_router(koc_discovery_router)
    app.include_router(koc_collection_router)
    app.include_router(ai_dataset_router)
    app.include_router(ai_router)
    app.include_router(ai_retraining_router)
    app.include_router(ai_monitoring_router)
    return app


app = create_app()
