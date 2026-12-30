"""Check chart data semantics, especially unknown prices versus recorded zero."""
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]

def test_koc_chart_uses_only_recorded_finite_metrics():
    result=subprocess.run(['node','--experimental-default-type=module','apps/backend/tests/koc_chart.mjs'],
        cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=20)
    assert result.returncode==0,result.stdout+result.stderr
