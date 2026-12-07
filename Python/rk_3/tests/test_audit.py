import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from audit import Auditor, Client, Response, report


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        if self.path == '/health': status, body = 200, {'status':'ok','service':'task'}
        elif self.path == '/tasks': status, body = 401, {'detail':'not authorized'}
        elif self.path == '/redirect':
            self.send_response(302); self.send_header('Location','http://127.0.0.1:1/'); self.end_headers(); return
        else: status, body = 404, {}
        raw=json.dumps(body).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        status=201 if body.get('title') else 422
        raw=json.dumps({'echo':body}).encode(); self.send_response(status); self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
        cls.url='http://127.0.0.1:'+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join()
    def setUp(self): self.client=Client({'task':self.url})
    def test_http_success(self):
        r=self.client.call('task','/health'); self.assertEqual(r.status,200); self.assertEqual(r.data['status'],'ok')
    def test_http_error_is_observation(self):
        self.assertEqual(self.client.call('task','/tasks').status,401)
    def test_http_post(self):
        r=self.client.call('task','/tasks','POST',body={'title':'тест'}); self.assertEqual(r.status,201); self.assertEqual(r.data['echo']['title'],'тест')
    def test_no_redirect(self): self.assertEqual(self.client.call('task','/redirect').status,302)
    def test_remote_rejected(self):
        with self.assertRaises(ValueError): Client({'task':'http://example.org'})
    def test_report_and_classification(self):
        a=Auditor(self.client); a.expect('ok','test','Good',Response(200,{},0),{200}); a.expect('bad','test','Bad',Response(500,{},0),{200}); a.expect('offline','test','Offline',Response(0,None,0),{200}); a.skip('skip','skip','reason')
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(report(a,Path(d)),2); s=json.loads((Path(d)/'report.json').read_text()); self.assertEqual(s['totals'],{'PASS':1,'FAIL':1,'ERROR':1,'SKIP':1}); self.assertEqual(s['pass_fraction'],.5); self.assertTrue((Path(d)/'report.html').exists())
    def test_bad_shape_fails(self):
        a=Auditor(self.client); self.assertFalse(a.expect('bad','test','Shape',Response(200,[],0),{200},lambda d:d['status']=='ok')); self.assertEqual(a.results[-1].status,'FAIL')
    def test_race_oracle(self):
        class Fake:
            urls={}; samples=[]
            def __init__(self): self.lock=threading.Lock(); self.n=0
            def call(self,service,path,method='GET',token=None,body=None):
                if method=='GET': return Response(200,{'status':'in_progress','version':2},1)
                with self.lock: self.n+=1; return Response(200 if self.n==1 else 409,{},1)
        a=Auditor(Fake()); a.race({'id':1,'version':1},'worker','admin'); self.assertTrue(all(x.status=='PASS' for x in a.results))

if __name__=='__main__': unittest.main()
