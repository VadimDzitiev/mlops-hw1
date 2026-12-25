"""One authenticated Redis read per explicit feature request."""
import asyncio
import json
import os
from urllib.parse import urlsplit


def command(*args):
    fields = [a.encode() for a in args]
    return b"*%d\r\n" % len(fields) + b"".join(
        b"$%d\r\n" % len(v) + v + b"\r\n" for v in fields)


async def read_features():
    host = os.environ["DB_HOST"]
    endpoint = urlsplit(host if "://" in host else "//" + host)
    reader, writer = await asyncio.open_connection(endpoint.hostname, endpoint.port or 6379)
    try:
        writer.write(command("AUTH", os.environ["DB_PASSWORD"]) +
                     command("GET", "iris:demo"))
        await writer.drain()
        if await reader.readline() != b"+OK\r\n":
            raise ValueError("AUTH failed")
        header = await reader.readline()
        if not header.startswith(b"$") or not 1 <= int(header[1:]) <= 1024:
            raise ValueError("Missing or invalid features")
        return json.loads(await reader.readexactly(int(header[1:])))
    finally:
        writer.close()
        await writer.wait_closed()
