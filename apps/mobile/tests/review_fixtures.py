"""Real FastAPI/RPC harness backed only by disposable PostgreSQL in RAM."""

import json
import subprocess
from contextlib import contextmanager
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from apps.backend.app.core.config import Settings
from apps.backend.app.core.security import RateLimiter
from apps.backend.app.main import create_app
from apps.backend.app.modules.studio.campaigns import CampaignService
from apps.backend.tests.test_auth import PROFILE, FakeAuth
from apps.mobile.koc_ai_mobile.config import MobileConfig
from apps.mobile.koc_ai_mobile.services.api_client import ApiClient
from apps.mobile.koc_ai_mobile.state.editing import initial_values, payload, today
from apps.mobile.tests.test_api_client import FastAPITransport

ROOT = Path(__file__).resolve().parents[3]
PGLITE = ROOT / ".local/frontend-tools/node_modules/@electric-sql/pglite/dist/index.js"


class ReviewHarness:
    def __init__(self):
        self.auth = FakeAuth()
        self.auth.profile.update(id=str(uuid4()), company_id=str(uuid4()))
        self.process = subprocess.Popen(
            ["node", "apps/backend/tests/campaign_postgres.mjs"],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        ready = self.process.stdout.readline()
        if not ready:
            raise AssertionError(self.process.stderr.read())
        assert json.loads(ready)["ready"]
        self.campaign_id = str(uuid4())
        self.row = {
            "id": self.campaign_id,
            "name": "Duyệt trên PostgreSQL tạm",
            "owner_id": self.auth.profile["id"],
            "objective": "Kiểm thử luồng mobile",
            "brief": "Thông điệp rõ ràng",
            "status": "draft",
            "total_budget_million": 60,
            "reserve_budget_million": 10,
            "start_date": today().isoformat(),
            "end_date": (today() + timedelta(days=20)).isoformat(),
            "kpi": {},
            "metadata": {"test_only": True},
        }
        self.actors = self.send(
            {"init": {"profile": self.auth.profile, "campaigns": [self.row]}}
        )["actors"]
        prepared = self.send({"prepare_manual": True})
        self.koc = prepared["koc"]
        self.system = prepared["system"]
        self.backend = create_app(Settings(session_secret="mobile-reviews-ephemeral"))
        self.backend.state.auth = self.auth
        self.backend.state.campaign_workflows = CampaignService(self)
        self.api = ApiClient(MobileConfig(), transport=FastAPITransport(self.backend))
        self.act_as("marketing")

    def send(self, message):
        self.process.stdin.write(json.dumps(message, ensure_ascii=True) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise AssertionError(self.process.stderr.read())
        result = json.loads(line)
        if "error" in result:
            error = RuntimeError(result["error"])
            error.code = result.get("code", "")
            raise error
        return result["data"]

    @contextmanager
    def client(self, **kwargs):
        actor = self.auth.profile["id"]
        harness = self

        class Client:
            def rpc(self, name, params):
                return SimpleNamespace(
                    execute=lambda: SimpleNamespace(
                        data=harness.send(
                            {"actor": actor, "name": name, "params": params}
                        )
                    )
                )

        yield Client()

    def act_as(self, role):
        actor = next(r for r in self.actors if r["role"] == role)
        self.auth.profile = {**actor, "company_id": self.row_company, "is_active": True}
        # This isolated harness switches test actors rapidly from a single fake IP.
        self.backend.state.limiter = RateLimiter()
        self.api.login(PROFILE["email"], "Valid@123")
        return deepcopy(self.auth.profile)

    @property
    def row_company(self):
        return self.actors[0]["company_id"]

    def data(self):
        return self.api.manual(self.campaign_id)

    def command(self, action, values, data=None, record=None, request_id=None):
        data = data or self.data()
        fields = initial_values(action, data, record)
        fields.update(values)
        return self.api.campaign_command(
            self.campaign_id,
            {
                "action": action,
                "payload": payload(action, fields, data, record),
                "request_id": request_id or str(uuid4()),
                "expected_updated_at": data["campaign"]["updated_at"],
            },
        )

    def setup_command(self, action, data):
        current = self.data()
        return self.api.campaign_command(
            self.campaign_id,
            {
                "action": action,
                "payload": data,
                "request_id": str(uuid4()),
                "expected_updated_at": current["campaign"]["updated_at"],
            },
        )

    def prepare_contract(self):
        self.setup_command(
            "shortlist_save",
            {"koc_id": self.koc, "group_type": "main", "notes": "Chỉ trong kiểm thử"},
        )
        link = self.data()["kocs"][0]["id"]
        self.setup_command(
            "fee_finalize", {"campaign_koc_id": link, "amount_million": "30"}
        )
        self.setup_command(
            "contract_save",
            {
                "campaign_koc_id": link,
                "deliverables": "Video kiểm thử",
                "usage_channels": ["TikTok"],
                "usage_months": 6,
                "exclusive_industry": False,
                "file_url": "https://example.org/test-contract.pdf",
            },
        )
        record = self.data()["contracts"][0]
        self.setup_command("contract_stage", {"id": record["id"], "status": "sent"})
        self.setup_command("contract_stage", {"id": record["id"], "status": "signed"})
        return link

    def close(self):
        self.api.close()
        self.process.stdin.close()
        self.process.wait(timeout=15)
        assert self.process.returncode == 0, self.process.stderr.read()
