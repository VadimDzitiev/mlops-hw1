"""Offline test with a temporary PVC substitute and a minimal RESP test double."""
import json
import os
import importlib
import socketserver
import tempfile
import threading
from pathlib import Path
import yaml
from fastapi.testclient import TestClient

cfg = yaml.safe_load(Path("check.yaml").read_text())
db = json.loads(Path("db.json").read_text())
docs = {o["kind"]: o for p in Path("k8s").glob("*.yaml")
        for o in yaml.safe_load_all(p.read_text()) if o["metadata"]["name"] != "feature-store"}
assert len(docs) == 7
spec = docs["Deployment"]["spec"]
container = spec["template"]["spec"]["containers"][0]
assert spec["replicas"] == 2 and container["volumeMounts"][0]["readOnly"]
assert container["image"] != cfg["updateImage"]
assert db["request"] == json.loads(Path(cfg["db"]["request"]).read_text())
assert docs["Service"]["spec"]["ports"][0]["port"] == cfg["port"]
value = db["initial"]


class Redis(socketserver.StreamRequestHandler):
    def handle(self):
        def read():
            n = int(self.rfile.readline()[1:])
            args = []
            for _ in range(n):
                size = int(self.rfile.readline()[1:])
                args.append(self.rfile.read(size).decode())
                assert self.rfile.read(2) == b"\r\n"
            return args
        assert read() == ["AUTH", "test-only"]
        assert read() == ["GET", db["key"]]
        self.wfile.write(f"+OK\r\n${len(value)}\r\n{value}\r\n".encode())


with tempfile.TemporaryDirectory() as tmp, socketserver.TCPServer(("127.0.0.1", 0), Redis) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    path = Path(tmp)/"tree.json"
    path.write_bytes(Path("tree.json").read_bytes())
    os.environ.update(MODEL_PATH=str(path), MODEL_NAME="iris", RELEASE="1",
                      DB_HOST="127.0.0.1:%s" % server.server_address[1], DB_PASSWORD="test-only")
    import app
    for name, version in [("iris","1"), ("iris","2"), ("iris","1"), ("renamed","1")]:
        os.environ.update(MODEL_NAME=name, RELEASE=version)
        importlib.reload(app)
        with TestClient(app.app) as c:
            url = "/v2/models/" + name
            assert c.get(url).json()["versions"] == [version]
            assert c.get("/v2/health/ready").status_code == 200
            assert c.post(url+"/infer",json=json.loads(Path(cfg["request"]).read_text())).json()["outputs"][0]["data"] == [0]
            for state, result in [("initial","before"),("changed","after")]:
                value = db[state]
                assert c.post(url+"/infer",json=db["request"]).json()["outputs"][0]["data"] == db[result]
    server.shutdown()
print("OK: manifests, config, versions, inference, Redis feature changes")
