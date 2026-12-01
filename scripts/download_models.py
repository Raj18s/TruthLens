"""Download the two pinned model checkpoints for offline desktop inference."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cpu_models import weights

for kind, filename in [("news", "pytorch_model.bin"), ("image", "model.safetensors")]:
    destination = ROOT / "models" / kind / filename
    if destination.is_file():
        continue
    with weights(kind) as verified:
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as pending:
            temporary = Path(pending.name)
        try:
            shutil.copyfile(verified, temporary)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
    print(f"Ready: {kind}")
