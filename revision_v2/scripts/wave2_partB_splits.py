import json
from pathlib import Path
import pandas as pd
from wave2_train_lib import run_training_job

ROOT = Path(r"D:\MHsoy2")
RES = ROOT / "revision_v2" / "results"
OUT_DIR = ROOT / "revision_v2" / "wave2_runs" / "partB"

splits_df = pd.read_csv(RES / "splits_all_protocols.csv")
leaf_df = splits_df[splits_df["task"] == "leaf"].copy()
uav_df = splits_df[splits_df["task"] == "uav"].copy()

LEAF6_CLASSES = ["frog_eye_leaf_spot", "healthy", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]
LEAF5_CLASSES = ["frog_eye_leaf_spot", "mosaic_virus", "pest_attack", "rust", "septoria_brown_spot"]
UAV4_CLASSES = ["healthy", "mosaic_virus", "pest_attack", "rust"]
ARCHS = ["convnext_tiny", "swin_t", "mobilevitv2_100"]

results = []
jobs = [
    ("leaf6_session", leaf_df, LEAF6_CLASSES, "fold_session"),
    ("leaf6_random", leaf_df, LEAF6_CLASSES, "fold_random"),
    ("leaf5_group", leaf_df, LEAF5_CLASSES, "fold_group"),
    ("uav4_random", uav_df, UAV4_CLASSES, "fold_random"),
]

for prefix, df_t, classes, fcol in jobs:
    for arch in ARCHS:
        rname = f"{prefix}_{arch}"
        res = run_training_job(
            run_name=rname, arch=arch, df_task=df_t, classes=classes,
            fold_col=fcol, out_dir=OUT_DIR, resolution=320, batch_size=16, epochs=15, reuse=True
        )
        res["task_protocol"] = prefix
        results.append(res)

pd.DataFrame(results).to_csv(RES / "wave2_partB_table13.csv", index=False)
(RES / "wave2_partB_summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
print("PART B COMPLETE")
