import subprocess
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[3]

@pytest.mark.skipif(not (ROOT/'.local/frontend-tools/node_modules/@electric-sql/pglite').exists(),reason='PGlite unavailable')
def test_directory_metrics_sql_in_disposable_ram_only():
    result=subprocess.run(['node','--max-old-space-size=512','apps/backend/tests/directory_metrics_postgres.mjs'],
        cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
    assert result.returncode==0,(result.stdout+result.stderr)[-4000:]
