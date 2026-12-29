"""Run release checks locally with an existing Blender installation."""
from pathlib import Path
import os
import subprocess
import sys
import modeling

root = modeling.ROOT
os.environ.update(PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1")
ref = root / "skills/reference-accurate-3d/scripts"
exe = modeling.discover("blender")
if not exe:
    sys.exit("Blender not found. Set BLENDER_BIN to its executable.")
python = [sys.executable, "-B"]
blender = [exe, "-b", "--factory-startup", "--disable-autoexec", "-t", "4", "--python-exit-code", "1", "--python"]

def check(*cmd):
    print("Running", *cmd, flush=True)
    subprocess.run(cmd, cwd=root, check=True)

check(*python, "tools/modeling.py", "doctor")
check(*python, "tools/test_detail_budget.py")
check(*python, "-m", "unittest", "discover", "-s", ref)
for file in ("reference_qa.py", "fit_cross_sections.py", "directional_curvature.py"):
    check(*python, ref/file, "self-test")
check(*blender, ref/"rig_clearance_qa.py", "--", "--self-test")
check(*blender, root/"skills/game-asset-qa/scripts/test_pipeline.py")
check(*python, "tools/test_workflow.py")
print("PASS: release checks")
