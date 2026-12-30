import secrets
from datetime import date
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from ..core.errors import AppError, supabase_error
from ..core.security import require_csrf
from ..modules.auth.schemas import (
    AccountSecurityData,
    ActivationData,
    EmailData,
    LoginData,
    RegistrationData,
    RegistrationStart,
    ReviewData,
    VerificationData,
)
from ..modules.members.schemas import InvitationData, PeopleQuery
from ..modules.monitoring import runtime_health
from ..modules.studio.campaigns import CampaignCommand
from ..modules.studio.files import BusinessFiles
from ..modules.studio.kocs import DirectoryQuery, KocCommand
from ..modules.studio.operations import AuditQuery, WorkspaceCommand
from ..modules.studio.schemas import (
    CampaignDraft,
    CampaignQuery,
    CampaignUpdate,
    KocQuery,
)
from ..modules.studio.service import StudioService
from ..modules.studio.spreadsheets import (
    MAX_UPLOAD,
    parse_measurements,
    report_bytes,
    template_bytes,
    workbook_bytes,
)

router = APIRouter(prefix="/api/v1")
MAX_FILE_SIZE = 5 * 1024 * 1024


def current_identity(request: Request):
    tokens = request.app.state.sessions.read(request)
    if not tokens:
        raise AppError("Bạn cần đăng nhập để tiếp tục.", 401)
    identity = request.app.state.auth.authenticate(tokens)
    if identity.get("refreshed_session"):
        request.state.refreshed_session = identity["refreshed_session"]
    return identity


def session_response(request: Request, result, message: str = "Đăng nhập thành công."):
    response = JSONResponse({"message": message, "redirect": "/app"})
    request.app.state.sessions.write(response, result.session)
    request.state.refreshed_session = None
    response.set_cookie("koc_csrf", secrets.token_urlsafe(32), secure=request.app.state.settings.cookie_secure,
                        samesite="lax", path="/")
    return response


@router.get("/health")
def health(request: Request):
    migration = "003_auth_onboarding.sql"
    try:
        with request.app.state.gateway.client(admin=True) as client:
            client.table("koc_profiles").select("id").limit(1).execute()
            client.table("company_registration_applications").select("applicant_id").limit(1).execute()
            migration = "004_member_invitations.sql"
            client.table("invitations").select("expires_at,delivery_status,last_sent_at").limit(0).execute()
        return {"status": "ok", "database": "connected", "onboarding": "ready", "members": "ready"}
    except AppError:
        raise
    except Exception as error:
        raise supabase_error(error, migration=migration) from None


@router.post("/auth/login", dependencies=[Depends(require_csrf)])
def login(data: LoginData, request: Request):
    request.app.state.limiter.check(request, "login", 10)
    result = request.app.state.auth.login(data)
    identity = request.app.state.auth.authenticate({"access_token": result.session.access_token,
                  "refresh_token": result.session.refresh_token, "expires_at": result.session.expires_at})
    request.app.state.auth.touch_login(identity["profile"]["id"])
    return session_response(request, result)


@router.post("/auth/register/start", dependencies=[Depends(require_csrf)])
def registration_start(data: RegistrationStart, request: Request):
    request.app.state.limiter.check(request, "signup", 3)
    result = request.app.state.auth.start_registration(data)
    response = JSONResponse({"message": "Mã xác minh đã được gửi. Hãy kiểm tra email của bạn." if not result.session
                            else "Email đã được xác nhận. Bạn có thể gửi hồ sơ.",
                            "requires_confirmation": result.session is None})
    if result.session:
        request.app.state.sessions.write(response, result.session)
    return response


@router.post("/auth/register/resend", dependencies=[Depends(require_csrf)])
def resend(data: EmailData, request: Request):
    request.app.state.limiter.check(request, "signup", 3)
    request.app.state.auth.resend(data.email)
    return {"message": "Nếu tài khoản đang chờ xác minh, mã mới đã được gửi tới email."}


@router.post("/auth/register/verify", dependencies=[Depends(require_csrf)])
def verify(data: VerificationData, request: Request):
    request.app.state.limiter.check(request, "verify", 8)
    result = request.app.state.auth.verify(data.email, data.token)
    if not result.session:
        raise AppError("Chưa thể xác minh email. Hãy gửi lại mã.")
    return session_response(request, result, "Email đã được xác minh.")


def validate_document(name: str, content: bytes):
    suffix = Path(name).suffix.lower()
    if len(content) == 0 or len(content) > MAX_FILE_SIZE:
        raise AppError("Mỗi tệp phải có nội dung và không vượt quá 5 MB.")
    if suffix == ".pdf" and content.startswith(b"%PDF-"):
        return "pdf", "application/pdf"
    if suffix in {".jpg", ".jpeg"} and content.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if suffix == ".png" and content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    raise AppError("Giấy tờ phải là tệp PDF, JPG hoặc PNG hợp lệ.")


async def upload_business_file(request, identity, campaign_id=None):
    request.app.state.limiter.check(request, f"business-file:{identity['profile']['id']}", 15)
    async with request.form(max_files=1, max_fields=2) as form:
        upload = form.get('file')
        if not isinstance(upload, UploadFile) or not upload.filename:
            raise AppError('Hãy chọn tệp PDF, JPG hoặc PNG.')
        content = await upload.read(MAX_FILE_SIZE+1)
        extension, mime = validate_document(upload.filename, content)
        return await run_in_threadpool(BusinessFiles(request.app.state.gateway).upload, identity, content,
            Path(upload.filename).name[:200], extension, mime, str(campaign_id) if campaign_id else None, str(form.get('document_type','')))


@router.post('/operations/documents', dependencies=[Depends(require_csrf)])
async def upload_company_document(request: Request, identity=Depends(current_identity)):
    return await upload_business_file(request,identity)


@router.post('/studio/campaigns/{campaign_id}/files', dependencies=[Depends(require_csrf)])
async def upload_campaign_file(campaign_id: UUID, request: Request, identity=Depends(current_identity)):
    return await upload_business_file(request,identity,campaign_id)


@router.post('/files/{kind}/{file_id}/url', dependencies=[Depends(require_csrf)])
def business_file_url(kind: str,file_id: UUID, request: Request,identity=Depends(current_identity)):
    return {'url':BusinessFiles(request.app.state.gateway).signed(identity,str(file_id),kind)}


@router.post("/auth/register", dependencies=[Depends(require_csrf)])
async def registration_submit(request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, "submit", 5)
    async with request.form(max_files=4, max_fields=30, max_part_size=4096) as form:
        try:
            values = {k: v for k, v in form.items() if not isinstance(v, UploadFile)}
            data = RegistrationData.model_validate(values)
        except ValidationError as error:
            errors = error.errors(include_input=False)
            message = errors[0]["msg"].removeprefix("Value error, ") if errors and errors[0]["type"] == "value_error" else "Thông tin đăng ký chưa hợp lệ. Hãy kiểm tra các trường bắt buộc và định dạng thông tin."
            raise AppError(message, 422) from None
        documents = {}
        for key in ("dkkd", "cccd", "uq", "tm"):
            upload = form.get(key)
            if isinstance(upload, UploadFile) and upload.filename:
                content = await upload.read(MAX_FILE_SIZE + 1)
                extension, content_type = validate_document(upload.filename, content)
                documents[key] = {"name": Path(upload.filename).name[:200], "content": content,
                                  "extension": extension, "content_type": content_type}
        application_id = await run_in_threadpool(request.app.state.auth.submit_registration, identity, data, documents)
    return {"message": "Đã nộp hồ sơ doanh nghiệp.", "application_id": application_id, "redirect": "/app"}


@router.post("/auth/activate", dependencies=[Depends(require_csrf)])
def activate(data: ActivationData, request: Request):
    request.app.state.limiter.check(request, "activate", 5)
    return session_response(request, request.app.state.auth.activate(data), "Tài khoản đã được kích hoạt.")


@router.post("/auth/logout", dependencies=[Depends(require_csrf)])
def logout(request: Request):
    tokens = request.app.state.sessions.read(request)
    if tokens:
        request.app.state.auth.logout(tokens)
    response = JSONResponse({"message": "Đã đăng xuất.", "redirect": "/auth/login"})
    request.app.state.sessions.clear(response)
    return response


@router.get("/auth/me")
def me(identity=Depends(current_identity)):
    return {"profile": identity["profile"]}


@router.post('/auth/account/{action}', dependencies=[Depends(require_csrf)])
def account_security(action: str,data: AccountSecurityData,request: Request,identity=Depends(current_identity)):
    if action not in ('password','revoke-others'):
        raise AppError('Thao tác bảo mật không hợp lệ.',404)
    request.app.state.limiter.check(request,f"account-security:{identity['profile']['id']}",5)
    result=request.app.state.auth.secure_account(identity,data,change_password=action=='password')
    return session_response(request,result,'Đã đổi mật khẩu.' if action=='password' else 'Đã thu hồi phiên làm mới trên các thiết bị khác.')


@router.get("/dashboard")
def dashboard(request: Request, identity=Depends(current_identity)):
    return request.app.state.dashboard.snapshot(identity)


@router.get('/operations')
def role_workspace(request: Request, identity=Depends(current_identity)):
    return request.app.state.operations.load(identity)


@router.get('/operations/health')
def operations_health(request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f'health:{identity["profile"]["id"]}', 30)
    return runtime_health(identity, request.app.state.started_at)


@router.get('/operations/audit')
def audit_search(request: Request, query: AuditQuery = Depends(), identity=Depends(current_identity)):
    return request.app.state.operations.rpc(identity, 'audit_search', {'p_query': query.model_dump(mode='json')})


@router.get('/operations/audit/{record_id}')
def audit_record(record_id: UUID, request: Request, identity=Depends(current_identity)):
    return request.app.state.operations.rpc(identity, 'audit_record', {'p_id': str(record_id)})


@router.get('/operations/kocs')
def personal_koc_directory(request: Request, query: KocQuery = Depends(), mode: str='discover', identity=Depends(current_identity)):
    if mode not in ('discover','followed','hidden'):
        raise AppError('Bộ lọc không hợp lệ.',422)
    return request.app.state.operations.rpc(identity,'manual_koc_directory',{'p_query':{**query.model_dump(mode='json'),'mode':mode}})


@router.get('/studio/kocs')
def koc_hub(request: Request, identity=Depends(current_identity)):
    return request.app.state.kocs.hub(identity)


@router.post('/studio/kocs/search', dependencies=[Depends(require_csrf)])
def koc_directory(data: DirectoryQuery, request: Request, identity=Depends(current_identity)):
    return request.app.state.kocs.directory(identity, data)


@router.get('/studio/kocs/{koc_id}')
def koc_profile(koc_id: UUID, request: Request, campaign_id: UUID | None = None, identity=Depends(current_identity)):
    return request.app.state.kocs.profile(identity, koc_id, campaign_id)


@router.get('/studio/kocs/{koc_id}/metrics')
def koc_metrics(koc_id: UUID, request: Request, campaign_id: UUID | None = None, identity=Depends(current_identity)):
    return request.app.state.kocs.metrics(identity, koc_id, campaign_id)


@router.post('/studio/kocs/commands', dependencies=[Depends(require_csrf)])
def koc_command(data: KocCommand, request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f"koc:{identity['profile']['id']}", 60)
    return request.app.state.kocs.command(identity, data)


@router.post('/operations/commands', dependencies=[Depends(require_csrf)])
def workspace_command(data: WorkspaceCommand, request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f"workspace:{identity['profile']['id']}", 60)
    return request.app.state.operations.command(identity, data)


@router.get('/operations/weekly')
def weekly_report(start: date,request: Request,identity=Depends(current_identity)):
    return request.app.state.campaign_workflows.call(identity,'weekly_report',{'p_from':start.isoformat()})


@router.get('/operations/weekly/export')
def weekly_export(start: date, request: Request, identity=Depends(current_identity)):
    data = request.app.state.campaign_workflows.call(identity, 'weekly_report', {'p_from': start.isoformat()})
    if not data.get('export_allowed'):
        raise AppError('Doanh nghiệp hoặc nền tảng đã tắt xuất báo cáo.', 403)
    sheets = [
        ('Tong hop', [['Tuần từ','Đến','Rủi ro đang mở','Điều kiện quá hạn'], [data['from'],data['to'],data['open_risks'],data['overdue_conditions']]]),
        ('Ket qua', [['Chiến dịch','Lượt xem','Tương tác','Đơn hàng','Doanh thu (triệu)','Chi phí (triệu)','Nguồn']] + [[r.get(k) for k in ('campaign_name','views','engagements','orders','revenue_million','cost_million','source')] for r in data['actuals']]),
        ('Quyet dinh', [['Chiến dịch','Quyết định','Lý do','Thời điểm']] + [[r.get(k) for k in ('campaign_name','decision','reason','decided_at')] for r in data['decisions']]),
        ('Da chi', [['Chiến dịch','Khoản chi','Số tiền (triệu)','Ngày chi']] + [[r.get(k) for k in ('campaign_name','label','amount_million','paid_at')] for r in data['payments']]),
    ]
    return Response(workbook_bytes(sheets), media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={'Content-Disposition':'attachment; filename="bao-cao-tuan.xlsx"'})


@router.get("/members")
def people(request: Request, query: PeopleQuery = Depends(), identity=Depends(current_identity)):
    return request.app.state.members.list(identity, query)


@router.get("/studio")
def studio_snapshot(request: Request, identity=Depends(current_identity)):
    return request.app.state.studio.snapshot(identity)


@router.get('/studio/home')
def studio_home(request: Request, identity=Depends(current_identity)):
    StudioService.authorize(identity)
    return request.app.state.operations.rpc(identity, 'marketing_home', {})


@router.get("/studio/campaigns")
def studio_campaigns(request: Request, query: CampaignQuery = Depends(), identity=Depends(current_identity)):
    return request.app.state.studio.campaigns(identity, query)


@router.get('/studio/portfolio')
def campaign_portfolio(request: Request, identity=Depends(current_identity)):
    return request.app.state.campaign_workflows.portfolio(identity)


@router.get('/studio/campaigns/{campaign_id}/workflow')
def campaign_workflow(campaign_id: UUID, request: Request, identity=Depends(current_identity)):
    return request.app.state.campaign_workflows.load(identity, str(campaign_id))


@router.get('/studio/campaigns/{campaign_id}/manual')
def manual_workspace(campaign_id: UUID, request: Request, identity=Depends(current_identity)):
    return request.app.state.campaign_workflows.manual(identity, str(campaign_id))


@router.get('/studio/campaigns/{campaign_id}/export')
def export_campaign(campaign_id: UUID, request: Request, kind: str='actuals', format: str='csv', identity=Depends(current_identity)):
    data = request.app.state.campaign_workflows.manual(identity, str(campaign_id))
    if not data.get('export_allowed'):
        raise AppError('Doanh nghiệp hoặc nền tảng đã tắt xuất báo cáo.', 403)
    return Response(report_bytes(data, kind, format), media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' if format=='xlsx' else 'text/csv; charset=utf-8', headers={'Content-Disposition': f'attachment; filename="bao-cao-{kind}.{format}"'})


def import_workspace(request, identity, campaign_id):
    data = request.app.state.campaign_workflows.manual(identity, str(campaign_id))
    if not data.get('can_manage') or data['campaign']['status']=='closed':
        raise AppError('Chỉ Marketing phụ trách được nhập kết quả cho chiến dịch chưa đóng.', 403)
    if data.get('business_schema_version') != 1:
        raise AppError('Cần chạy 014_business_completion.sql sau 013 trong Supabase SQL Editor.', 503)
    return data


@router.get('/studio/campaigns/{campaign_id}/import-template')
def results_template(campaign_id: UUID, request: Request, kind: str='actuals', identity=Depends(current_identity)):
    data = import_workspace(request, identity, campaign_id)
    return Response(template_bytes(kind, data), media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={'Content-Disposition': f'attachment; filename="mau-{kind}.xlsx"'})


@router.post('/studio/campaigns/{campaign_id}/import-preview', dependencies=[Depends(require_csrf)])
async def results_preview(campaign_id: UUID, request: Request, kind: str='actuals', identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f'results-import:{identity["profile"]["id"]}', 12)
    data = await run_in_threadpool(import_workspace, request, identity, campaign_id)
    form = await request.form(max_files=1, max_fields=2)
    file = form.get('file')
    if not isinstance(file, UploadFile):
        raise AppError('Hãy chọn tệp CSV hoặc Excel.', 422)
    try:
        content = await file.read(MAX_UPLOAD + 1)
        result = await run_in_threadpool(parse_measurements, content, file.filename, kind, data)
    finally:
        await file.close()
    return {**result, 'expected_updated_at': data['campaign']['updated_at']}


@router.post('/studio/campaigns/{campaign_id}/commands', dependencies=[Depends(require_csrf)])
def campaign_command(campaign_id: UUID, data: CampaignCommand, request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f"campaign-command:{identity['profile']['id']}", 60)
    return request.app.state.campaign_workflows.command(identity, str(campaign_id), data)


@router.get("/studio/campaigns/{campaign_id}")
def studio_campaign(request: Request, campaign_id: UUID, identity=Depends(current_identity)):
    return request.app.state.studio.campaign_detail(identity, str(campaign_id))


@router.get('/studio/workbench')
def marketing_workbench(request: Request, campaign_id: UUID | None = None, identity=Depends(current_identity)):
    return request.app.state.workbench.load(identity, str(campaign_id) if campaign_id else None)


@router.get('/studio/kocs')
def marketing_kocs(request: Request, query: KocQuery = Depends(), identity=Depends(current_identity)):
    return request.app.state.workbench.discover(identity, query)


@router.post('/studio/campaigns', dependencies=[Depends(require_csrf)])
def create_marketing_campaign(data: CampaignDraft, request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f"campaign-create:{identity['profile']['id']}", 15)
    return request.app.state.workbench.create_campaign(identity, data)


@router.get('/studio/campaigns/{campaign_id}/draft')
def marketing_campaign_draft(campaign_id: UUID, request: Request, identity=Depends(current_identity)):
    return request.app.state.workbench.draft(identity, str(campaign_id))


@router.put('/studio/campaigns/{campaign_id}', dependencies=[Depends(require_csrf)])
def update_marketing_campaign(campaign_id: UUID, data: CampaignUpdate, request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f"campaign-update:{identity['profile']['id']}", 30)
    return request.app.state.workbench.update_campaign(identity, str(campaign_id), data)


@router.post("/members/invitations", dependencies=[Depends(require_csrf)])
def invite_member(data: InvitationData, request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f"invite:{identity['profile']['id']}", 15)
    return request.app.state.members.create(identity, data)


@router.post("/members/invitations/{invitation_id}/resend", dependencies=[Depends(require_csrf)])
def resend_invitation(invitation_id: UUID, request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f"invite:{identity['profile']['id']}", 15)
    return request.app.state.members.resend(identity, str(invitation_id))


@router.post("/members/invitations/{invitation_id}/revoke", dependencies=[Depends(require_csrf)])
def revoke_invitation(invitation_id: UUID, request: Request, identity=Depends(current_identity)):
    request.app.state.limiter.check(request, f"revoke:{identity['profile']['id']}", 30)
    return request.app.state.members.revoke(identity, str(invitation_id))


@router.post("/admin/registrations/{application_id}/review", dependencies=[Depends(require_csrf)])
def review(application_id: UUID, data: ReviewData, request: Request, identity=Depends(current_identity)):
    request.app.state.dashboard.review(identity, str(application_id), data)
    return {"message": "Đã phê duyệt doanh nghiệp." if data.decision == "approve" else "Đã từ chối hồ sơ."}


@router.post("/admin/registrations/{application_id}/documents/{key}", dependencies=[Depends(require_csrf)])
def document(application_id: UUID, key: str, request: Request, identity=Depends(current_identity)):
    return {"url": request.app.state.dashboard.document_url(identity, str(application_id), key)}
