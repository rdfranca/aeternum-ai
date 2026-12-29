import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import threading
import unittest
import urllib.error
import urllib.request
from src.aeternum.__main__ import load_records
from src.aeternum.rag import ExtractiveDemo
from src.aeternum.vector_search import HashingEmbedder
from src.aeternum.web import DemoApp,handler_factory

FIXTURE=Path(__file__).resolve().parents[1]/"data"/"synthetic.jsonl"

class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app=DemoApp(load_records(FIXTURE),HashingEmbedder(),ExtractiveDemo(),"Teste")
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),handler_factory(app))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url=f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def test_assets_and_config(self):
        with urllib.request.urlopen(self.url+"/") as response:
            self.assertIn("Aeternum",response.read().decode())
            self.assertIn("script-src 'self'",response.headers["Content-Security-Policy"])
        for asset in ("/styles.css","/app.js"):
            with urllib.request.urlopen(self.url+asset) as response:
                self.assertTrue(response.read())
        with urllib.request.urlopen(self.url+"/api/config") as response:
            self.assertTrue(json.load(response)["synthetic_only"])

    def post(self,question,origin=None):
        headers={"Content-Type":"application/json"}
        if origin is not None:
            headers["Origin"]=origin
        req=urllib.request.Request(self.url+"/api/ask",data=json.dumps({"question":question}).encode(),headers=headers)
        return urllib.request.urlopen(req)

    def test_end_to_end(self):
        with self.post("acolhimento",self.url) as response:
            result=json.load(response)
            self.assertEqual(result["status"],"answered")
            self.assertEqual(result["citations"][0]["id"],"test-001")

    def test_bad_input_and_cross_origin(self):
        with self.assertRaises(urllib.error.HTTPError) as bad:
            self.post(" ")
        self.assertEqual(bad.exception.code,400)
        with self.assertRaises(urllib.error.HTTPError) as blocked:
            self.post("acolhimento","https://example.org")
        self.assertEqual(blocked.exception.code,403)

    def test_rejects_nonlocal_host(self):
        req=urllib.request.Request(self.url+"/",headers={"Host":"example.org"})
        with self.assertRaises(urllib.error.HTTPError) as blocked:
            urllib.request.urlopen(req)
        self.assertEqual(blocked.exception.code,403)
