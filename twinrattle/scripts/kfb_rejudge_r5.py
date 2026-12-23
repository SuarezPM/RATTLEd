"""Record batch r5 again from its kept WORK (no rebuild)."""
from pathlib import Path
from twinrattle import kfb
w=Path("../lab/scratch/tr-kfb-r5").resolve()
sk=[l for l in (w/"work/skipped").read_text().splitlines() if " cases::" in l and "::unused: " not in l]
for m in kfb.record_reference([kfb.REPO/"kfb/items"/f"KFB-{i}" for i in ("R06","R17","R26")], w, {"rc":1,"stderr":"see run 01MAEZ4VVF8345AQR341ZXABDD","skipped_cases":sk}):
    print(m["kfb_id"],m["status"],m["outcomes"]["R"])
