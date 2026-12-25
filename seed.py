"""Seed a new PVC once from the pinned HF export in the image."""
import json
import os
from pathlib import Path
import tempfile

target = Path(os.environ["MODEL_PATH"])
target.parent.mkdir(parents=True, exist_ok=True)
if not target.exists():
    data = Path("/service/tree.json").read_bytes()
    assert json.loads(data)["nodes"]
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        f.write(data)
    os.chmod(f.name, 0o444)
    os.replace(f.name, target)
assert json.loads(target.read_bytes())["nodes"]
print("Model ready:", target)
