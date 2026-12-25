import runpy
import http.client
from fastapi.testclient import TestClient
from app import app

class Local:
    def __init__(self, *args, **kwargs):
        self.client = TestClient(app)
        self.client.__enter__()

    def request(self, method, url, payload, headers):
        self.response = self.client.request(method, url, content=payload, headers=headers)
        self.response.status = self.response.status_code

    def getresponse(self):
        return self.response

    def close(self):
        self.client.__exit__(None, None, None)

http.client.HTTPConnection = Local
runpy.run_path("check.py")
