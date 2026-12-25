import asyncio
import os
import time
from features import read_features
import json
import math
import struct
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
NAME = os.environ["MODEL_NAME"]
VERSION = os.environ["RELEASE"]
path = Path(os.environ["MODEL_PATH"])
for _ in range(90):
    if path.is_file():
        break
    time.sleep(1)
artifact = json.loads(path.read_text())
if not artifact["nodes"] or len(artifact["mean"]) != 4 or len(artifact["scale"]) != 4:
    raise RuntimeError("Invalid model")
tree = artifact["nodes"]
model = "/v2/models/{name}"
versioned = model + "/versions/{version}"
features = dict(name="features", datatype="FP32", shape=[1, 4])
label = dict(name="class_id", datatype="INT64", shape=[1])


def error(message, status=400):
    return JSONResponse({"error": message}, status_code=status)


@app.exception_handler(404)
@app.exception_handler(405)
async def routing_error(request, exc):
    return error(str(exc.detail), exc.status_code)


@app.get("/v2")
async def server():
    return dict(name="iris-server", version=VERSION, extensions=[])


@app.get("/v2/health/live")
@app.get("/v2/health/ready")
async def health():
    return Response(status_code=200)


def exists(name, version):
    return name == NAME and version == VERSION


@app.get(model + "/ready")
@app.get(versioned + "/ready")
async def ready(name: str, version: str = VERSION):
    return Response() if exists(name, version) else error("Unknown model", 404)


@app.get(model)
@app.get(versioned)
async def metadata(name: str, version: str = VERSION):
    if not exists(name, version):
        return error("Unknown model", 404)
    return dict(name=name, versions=[VERSION], platform="sklearn",
                inputs=[features], outputs=[label])


def predict(row):
    values = [(float(v)-m)/s for v,m,s in zip(row, artifact["mean"], artifact["scale"])]
    limit = 3.4028234663852886e38
    row = struct.unpack("4f", struct.pack("4f", *(max(-limit, min(limit, v)) for v in values)))
    i = 0
    while True:
        column, threshold, left, right, result = tree[i]
        if left == -1:
            return result
        i = left if row[column] <= threshold else right


def params(obj):
    p = obj.get("parameters", {})
    return isinstance(p, dict) and all(type(v) in (str, bool, int)
                                       for v in p.values())


@app.post(model + "/infer")
@app.post(versioned + "/infer")
async def infer(request: Request, name: str, version: str = VERSION):
    if not exists(name, version):
        return error("Unknown model", 404)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 65536:
            return error("Request too large", 413)
        raw.extend(chunk)
    try:
        body = json.loads(raw)
        if not isinstance(body, dict) or not params(body):
            return error("Invalid request")
        inputs = body.get("inputs")
        if not isinstance(inputs, list) or len(inputs) != 1:
            return error("Expected one input")
        x = inputs[0]
        if (not isinstance(x, dict) or not params(x)
                or any(x.get(k) != v for k, v in features.items())
                or any(type(d) is not int for d in x["shape"])):
            return error("Expected features FP32 [1,4]")
        values = x.get("data")
        if body.get("parameters", {}).get("use_db") is True:
            try:
                values = await asyncio.wait_for(read_features(), timeout=2)
            except (OSError, ValueError, KeyError, EOFError, asyncio.TimeoutError):
                return error("Feature store unavailable", 503)
        if isinstance(values, list) and len(values) == 1:
            values = values[0]
        if (not isinstance(values, list) or len(values) != 4
                or any(type(v) not in (int, float) or not math.isfinite(v)
                       or abs(v) > 3.4028234663852886e38 for v in values)):
            return error("Expected four finite FP32 numbers")
        outputs = body.get("outputs", [])
        if not isinstance(outputs, list) or len(outputs) > 1 or any(
                not isinstance(o, dict) or o.get("name") != label["name"]
                or not params(o) for o in outputs):
            return error("Invalid output")
        row = struct.unpack("4f", struct.pack("4f", *values))
        reply = dict(model_name=name, model_version=version,
                     outputs=[dict(label, data=[predict(row)])])
        if "id" in body:
            if not isinstance(body["id"], str):
                return error("Invalid id")
            reply["id"] = body["id"]
        return JSONResponse(reply)
    except (ValueError, OverflowError, RecursionError, struct.error):
        return error("Invalid JSON or FP32 value")
