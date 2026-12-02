"""Protect the deployed catalog against the frozen baseline across review batches."""
import json,subprocess
from pathlib import Path
from catalog_guard import validate
ROOT=Path(__file__).resolve().parents[1]
before=json.loads(subprocess.check_output(['git','show','50d8c95941a3dcb10e5669e5ebbe40eac5b4ce12:books.json'],cwd=ROOT))
proofs=[]
for p in [ROOT/'updates/2026-12-completeness/addition-evidence.json',*sorted((ROOT/'updates/runs').glob('*/addition-evidence.json'))]:
 if p.exists():proofs.extend(json.loads(p.read_bytes()))
print(json.dumps(validate(before,json.loads((ROOT/'books.json').read_bytes()),proofs),ensure_ascii=False))
