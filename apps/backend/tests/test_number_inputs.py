import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]

def test_vietnamese_numeric_units_and_decimal_separators():
    result=subprocess.run(['node','--experimental-default-type=module','apps/backend/tests/number_inputs.mjs'],
        cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=20)
    assert result.returncode==0,result.stdout+result.stderr
