import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from statistics import median

port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
base = "/v2/models/iris"
path = base + "/infer"


def call(url, data=None, code=200, conn=None):
    c = conn or HTTPConnection("127.0.0.1", port, timeout=5)
    payload = data if isinstance(data, bytes) else json.dumps(data) if data is not None else None
    c.request("POST" if payload is not None else "GET", url, payload,
              {"Content-Type": "application/json"})
    r = c.getresponse()
    content = r.read()
    if conn is None:
        c.close()
    assert r.status == code, (url, r.status, content)
    result = json.loads(content) if content else {}
    if code != 200:
        assert "error" in result
    return result


for _ in range(60):
    try:
        call("/v2/health/ready")
        break
    except OSError:
        time.sleep(0.5)
call("/v2/health/live")
assert call("/v2")["extensions"] == []
meta = call(base)
assert call(base + "/versions/1") == meta
for suffix in ("", "/versions/1"):
    call(base + suffix + "/ready")
call(base + "/versions/2", code=404)
call("/v2/models/missing/infer", {}, 404)
x, = meta["inputs"]
out, = meta["outputs"]
assert x["shape"] == [1, 4] and x["datatype"] == "FP32"
assert out["shape"] == [1] and out["datatype"] == "INT64"


def body(row):
    return {"id": "42", "inputs": [dict(x, data=row)], "outputs": [{"name": out["name"]}]}


def verify(reply):
    assert reply["id"] == "42" and reply["model_name"] == "iris"
    assert reply["model_version"] == "1"
    result, = reply["outputs"]
    value, = result["data"]
    assert result == dict(out, data=[value]) and value in (0, 1, 2)
    return value


sample = [5.1, 3.5, 1.4, 0.2]
assert verify(call(base + "/versions/1/infer", body([sample]))) == 0
rng = random.Random(42)
for _ in range(250):
    verify(call(path, body([rng.uniform(-1e8, 1e8) for _ in range(4)])))
for v in [[], [1], None, [True]*4, ["1"]*4, [1e39]*4, [0]*5, [float("nan")]*4]:
    call(path, body(v), 400)
for change in [dict(shape=[4]), dict(shape=[True,4]), dict(datatype="INT32"), dict(name="bad")]:
    req = body(sample)
    req["inputs"][0].update(change)
    call(path, req, 400)
for bad in [b"{", {}, [], {"inputs":[None]}, dict(body(sample), outputs=[{}])]:
    call(path, bad, 400)
call(path, b"x"*65537, 413)
print("Contract checks passed")
payload = json.dumps(body(sample)).encode()


def worker(n):
    c = HTTPConnection("127.0.0.1", port, timeout=5)
    times = []
    errors = 0
    for _ in range(n):
        start = time.perf_counter()
        try:
            assert verify(call(path, payload, conn=c)) == 0
            times.append(1000*(time.perf_counter()-start))
        except Exception:
            errors += 1
            c.close()
    c.close()
    return times, errors


with ThreadPoolExecutor(8) as pool:
    start = time.perf_counter()
    runs = list(pool.map(worker, [500]*8))
    duration = time.perf_counter()-start
times = sorted(t for run, _ in runs for t in run)
errors = sum(e for _, e in runs)
print(f"8 clients, 4000 requests, {errors} errors, {duration:.3f} s, {len(times)/duration:.1f} successful req/s")
if times:
    print("Latency ms:", {p: round(times[(len(times)*p-1)//100], 3) for p in (50,95,99)})
assert errors == 0
