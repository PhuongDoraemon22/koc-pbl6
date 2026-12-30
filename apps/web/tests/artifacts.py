"""Screenshot files are opt-in; layout and interaction checks always run."""
import os
from contextlib import contextmanager
from unittest.mock import patch

from playwright.sync_api import Locator, Page


def screenshots_enabled():
    return os.environ.get('KOC_WEB_QA_SCREENSHOTS') == '1'


@contextmanager
def screenshot_policy():
    if screenshots_enabled():
        yield
    else:
        # Also covers legacy browser helpers invoked by these web checks.
        with patch.object(Page, 'screenshot', return_value=None), patch.object(Locator, 'screenshot', return_value=None):
            yield
