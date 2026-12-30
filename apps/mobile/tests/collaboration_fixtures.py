"""Extend isolated PostgreSQL test fixtures with KOC source data in RAM."""

from apps.backend.app.modules.studio.kocs import KocService
from apps.mobile.tests.review_fixtures import ReviewHarness


class CollaborationHarness(ReviewHarness):
    def __init__(self):
        super().__init__()
        self.backend.state.kocs = KocService(self)
        self.candidates = self.send({"prepare_kocs": True})

    def command(self, action, values, data=None, record=None, request_id=None):
        data = {**(data or self.data()), "_collab_record": record or {}}
        return super().command(action, values, data, record, request_id)
