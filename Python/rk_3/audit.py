#!/usr/bin/env python3
"""Independent HTTP black-box audit for Homework_6. Python 3.11+, stdlib only."""
import argparse
import concurrent.futures as cf
import dataclasses
import datetime as dt
import getpass
import html
import json
import math
import statistics
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path


@dataclasses.dataclass
class Response:
    status: int
    data: object
    ms: float


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Client:
    def __init__(self, urls, timeout=5):
        self.urls = urls
        self.timeout = timeout
        self.samples = []
        for url in urls.values():
            u = urllib.parse.urlsplit(url)
            if u.scheme != 'http' or u.hostname not in ('127.0.0.1', 'localhost', '::1') or u.username or u.password or u.path not in ('', '/') or u.query or u.fragment:
                raise ValueError('Only explicit loopback HTTP targets are permitted in this lab profile')
            if u.hostname == 'localhost':
                raise ValueError('Use 127.0.0.1 or [::1] rather than localhost')

    def call(self, service, path, method='GET', token=None, body=None):
        url = self.urls[service].rstrip('/') + path
        headers = {'Accept': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
            headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        start = time.monotonic()
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
            try:
                with opener.open(req, timeout=self.timeout) as res:
                    status, raw = res.status, res.read(2_000_001)
            except urllib.error.HTTPError as res:
                status, raw = res.code, res.read(2_000_001)
            try:
                value = json.loads(raw) if len(raw) <= 2_000_000 else None
            except (ValueError, UnicodeError):
                value = None
        except (OSError, urllib.error.URLError, TimeoutError):
            status, value = 0, None
        out = Response(status, value, round((time.monotonic() - start)*1000, 2))
        self.samples.append((service, status, out.ms))
        return out


@dataclasses.dataclass
class Finding:
    id: str
    category: str
    name: str
    status: str
    severity: str
    evidence: str


class Blocked(Exception):
    pass


class Auditor:
    def __init__(self, client, wait=12, workers=4, race_trials=20):
        self.c = client
        self.wait = wait
        self.workers = workers
        self.race_trials = race_trials
        self.metrics = []
        self.race_stats = {}
        self.results = []
        self.run_id = 'bb' + secrets.token_hex(5)

    def check(self, key, cat, name, ok, evidence='', severity='medium'):
        status = 'PASS' if ok is True else 'FAIL' if ok is False else 'ERROR'
        self.results.append(Finding(key, cat, name, status, severity, evidence))
        print(f'{status:5} {key:12} {name}: {evidence}', flush=True)
        return ok is True

    def skip(self, key, name, reason):
        self.results.append(Finding(key, 'coverage', name, 'SKIP', 'info', reason))
        print(f'SKIP  {key:12} {name}: {reason}', flush=True)

    def expect(self, key, cat, name, response, codes, predicate=lambda x: True, severity='medium'):
        if response.status == 0:
            return self.check(key, cat, name, None, 'HTTP unavailable/timeout', severity)
        try:
            ok = response.status in codes and bool(predicate(response.data))
        except (TypeError, KeyError, AttributeError, ValueError, IndexError):
            ok = False
        return self.check(key, cat, name, ok, f'HTTP {response.status}; expected {sorted(codes)}; {response.ms:.1f} ms; response assertion: {"OK" if ok else "not satisfied"}', severity)

    def require(self, key, cat, name, response, codes, predicate=lambda x: isinstance(x, dict)):
        if not self.expect(key, cat, name, response, codes, predicate):
            raise Blocked(name)
        return response.data

    def task(self, path, method='GET', token=None, body=None):
        return self.c.call('task', path, method, token, body)

    def baseline(self):
        paths = {'task':['/auth/login-json','/tasks','/tasks/{task_id}/status','/employees'], 'notification':['/notifications','/events'], 'audit':['/audit','/events']}
        for service, protected in [('task','/tasks'),('notification','/notifications'),('audit','/audit')]:
            h = self.c.call(service,'/health')
            self.expect('health-'+service,'availability',f'{service}: health',h,{200},lambda d:d['status']=='ok' and d['service']==service)
            s = self.c.call(service,'/openapi.json')
            self.expect('spec-'+service,'contract',f'{service}: OpenAPI',s,{200},lambda d:all(p in d['paths'] for p in paths[service]))
            if service == 'audit' and s.status == 200 and isinstance(s.data,dict):
                methods = {method.lower() for path, methods in s.data.get('paths',{}).items()
                           if path.startswith('/audit') and isinstance(methods,dict)
                           for method in methods}
                self.check('audit-readonly','events','Audit log has no PUT/PATCH/DELETE endpoints',
                           not bool(methods & {'put','patch','delete'}),
                           f'OpenAPI methods for /audit*: {sorted(methods)}',severity='high')
            for label, token in [('anonymous',None),('invalid','invalid-test-token')]:
                r = self.c.call(service,protected,token=token)
                self.expect(f'{label}-{service}','access',f'{service}: {label} access rejected',r,{401,403},severity='high')
        for service in ('notification','audit'):
            # Missing credentials should be rejected even for a harmless empty body.
            r=self.c.call(service,'/events','POST',body={})
            if r.status == 422:
                self.skip('internal-'+service,'Internal endpoint authentication','422: validation occurred; no conclusion about authentication')
            else:
                self.expect('internal-'+service,'access','Internal event endpoint without service key',r,{401,403},severity='high')

    def login(self, name, password, key):
        return self.require(key,'auth','Login '+key,self.task('/auth/login-json','POST',body={'login':name,'password':password}),{200},lambda d:isinstance(d.get('access_token'),str) and bool(d['access_token']))['access_token']

    def full(self, admin_name, admin_password):
        admin = self.login(admin_name,admin_password,'admin')
        self.expect('bad-password','auth','Incorrect password rejected',self.task('/auth/login-json','POST',body={'login':admin_name,'password':secrets.token_urlsafe(24)}),{401,403},severity='high')
        departments=self.require('departments','contract','Department catalog',self.task('/departments',token=admin),{200},lambda x:isinstance(x,list) and len({d['id'] for d in x})>=3)
        a,b,c=[d['id'] for d in departments[:3]]
        actors={}
        for label, dep in [('author',a),('worker',b),('outsider',c)]:
            login=f'{self.run_id}-{label}'
            password=secrets.token_urlsafe(20)
            data=self.require('create-'+label,'setup','Create isolated '+label,self.task('/employees','POST',admin,{'login':login,'full_name':'Blackbox '+label,'password':password,'department_id':dep,'role':'employee'}),{201},lambda d:isinstance(d.get('id'),int))
            actors[label]=(data['id'],self.login(login,password,label))
        aid,author=actors['author']; wid,worker=actors['worker']; oid,outsider=actors['outsider']
        self.expect('admin-only','access','Employee cannot read outbox',self.task('/outbox',token=author),{403},severity='high')
        self.expect('audit-role','access','Employee cannot read audit',self.c.call('audit','/audit',token=author),{403},severity='high')
        def create(suffix):
            return self.require('new-'+suffix,'workflow','Create '+suffix,self.task('/tasks','POST',author,{'title':self.run_id+' '+suffix,'to_department':b,'assignee':wid,'priority':'high'}),{201},lambda d:d['status']=='new' and d['to_department']==b and isinstance(d['id'],int))
        def state(tid, tok, status, comment=None):
            body={'status':status}
            if comment is not None: body['comment']=comment
            return self.task(f'/tasks/{tid}/status','POST',tok,body)
        def snapshot(tid):
            return self.task(f'/tasks/{tid}',token=admin)
        def verify_unchanged(key, before, after):
            self.expect(key,'integrity','Rejected operation leaves state/version unchanged',after,{200},lambda d:all(d[k]==before[k] for k in ('id','status','version','title','to_department')),severity='high')
        t=create('lifecycle'); tid=t['id']; p=f'/tasks/{tid}'
        self.expect('foreign-get','access','Unrelated employee cannot read isolated task',self.task(p,token=outsider),{403,404},severity='high')
        self.expect('foreign-list','access','Unrelated employee list excludes task',self.task('/tasks',token=outsider),{200},lambda d:isinstance(d,list) and all(x['id']!=tid for x in d),severity='high')
        self.expect('jump','workflow','Cannot skip directly to done',state(tid,author,'done'),{409},severity='high')
        self.expect('wrong-actor','access','Author cannot accept recipient task',state(tid,author,'in_progress'),{403},severity='high')
        verify_unchanged('unchanged-new',t,snapshot(tid))
        self.require('accept','workflow','Recipient accepts',state(tid,worker,'in_progress'),{200},lambda d:d['status']=='in_progress')
        self.require('review','workflow','Recipient requests review',state(tid,worker,'on_review'),{200},lambda d:d['status']=='on_review')
        self.expect('self-approve','access','Recipient cannot approve own work',state(tid,worker,'done'),{403},severity='high')
        closed=self.require('approve','workflow','Author approves',state(tid,author,'done'),{200},lambda d:d['status']=='done')
        self.expect('closed-patch','workflow','Closed task cannot be edited',self.task(p,'PATCH',author,{'title':'Audit closed edit'}),{409})
        verify_unchanged('unchanged-closed',closed,snapshot(tid))
        # Cross-service observation: bounded polling, no internal service key or DB.
        self.events(tid,admin,4)
        before=self.c.call('audit',f'/audit?task_id={tid}',token=admin)
        retry=self.task('/outbox/retry','POST',admin)
        self.expect('retry','events','Outbox retry accepted',retry,{200})
        after=self.c.call('audit',f'/audit?task_id={tid}',token=admin)
        if before.status==200 and isinstance(before.data,list) and before.data:
            self.expect('append-only','events','Observed historical events preserved after retry',after,{200},lambda d:all(x in d for x in before.data) and len({x['event_id'] for x in d})==len(d),severity='high')
        else: self.skip('append-only','History preservation','No baseline history')
        t2=create('rejection'); n=t2['id']
        active=self.require('accept-reject','workflow','Accept task before rejection',state(n,worker,'in_progress'),{200},lambda d:d['status']=='in_progress')
        self.expect('reject-empty','validation','Rejection requires comment',state(n,worker,'rejected'),{422})
        verify_unchanged('unchanged-reject',active,snapshot(n))
        self.require('reject-valid','workflow','Reject with comment',state(n,worker,'rejected','Blackbox reason'),{200},lambda d:d['status']=='rejected')
        self.expect('comment-history','integrity','Rejection comment persisted',self.task(f'/tasks/{n}/comments',token=admin),{200},lambda d:any(x.get('text')=='Blackbox reason' for x in d))
        t3=create('transfer'); n=t3['id']
        self.require('accept-transfer','workflow','Accept before transfer',state(n,worker,'in_progress'),{200},lambda d:d['status']=='in_progress')
        self.expect('transfer','workflow','Transfer resets state and assignee',self.task(f'/tasks/{n}/transfer','POST',admin,{'to_department':c,'comment':'Blackbox transfer'}),{200},lambda d:d['status']=='new' and d['to_department']==c and d['assignee'] is None)
        self.fuzz(author,b)
        self.race_suite(lambda i: create(f'race-{i:02d}'), worker, admin)
        self.expect('foreign-notification','access','Unrelated department cannot see lifecycle notifications',self.c.call('notification',f'/notifications?department={b}',token=outsider),{200,403},lambda d:(isinstance(d,list) and all(x['task_id']!=tid for x in d)) or (isinstance(d,dict) and 'detail' in d),severity='high')
        # Deactivation is intentionally last. Only our generated employee is changed.
        self.expect('deactivate','auth','Deactivate generated employee',self.task(f'/employees/{oid}/state','PATCH',admin,{'is_active':False}),{200})
        self.expect('revocation-task','auth','Old token rejected by Task after deactivation',self.task('/auth/me',token=outsider),{401,403},severity='high')
        self.expect('revocation-notification','policy','Old token rejected by Notification (strict policy)',self.c.call('notification','/notifications',token=outsider),{401,403},severity='high')

    def events(self, tid, admin, expected):
        deadline=time.monotonic()+self.wait
        while True:
            ar=self.c.call('audit',f'/audit?task_id={tid}',token=admin)
            nr=self.c.call('notification','/notifications?limit=500',token=admin)
            rows=ar.data if isinstance(ar.data,list) else []
            notes=[x for x in nr.data if x.get('task_id')==tid] if isinstance(nr.data,list) else []
            if (len(rows)>=expected and notes) or time.monotonic()>=deadline: break
            time.sleep(.5)
        self.expect('audit-events','events','Lifecycle audit events exactly once',ar,{200},lambda d:len(d)==expected and Counter(x['action'] for x in d)==Counter({'task_created':1,'status_changed':3}) and len({x['event_id'] for x in d})==expected,severity='high')
        self.expect('notifications','events','Creation notification observable',nr,{200},lambda d:any(x['task_id']==tid and x['event_type']=='task_created' for x in d),severity='high')

    def fuzz(self, token, dep):
        base={'title':self.run_id+' invalid','to_department':dep,'priority':'high'}
        cases=[('title-empty',{'title':''}),('title-short',{'title':'a'}),('title-long',{'title':'x'*201}),('department-zero',{'to_department':0}),('department-negative',{'to_department':-1}),('priority-invalid',{'priority':'invalid'}),('title-null',{'title':None}),('title-object',{'title':{'value':'x'}}),('deadline-invalid',{'deadline':'not-a-date'}),('description-long',{'description':'x'*10001})]
        for label, patch in cases:
            self.expect('fuzz-'+label,'validation','Reject '+label,self.task('/tasks','POST',token,{**base,**patch}),{422})

    def race(self, task, worker, admin, label='', verify_audit=False):
        """One independent contest: exactly one success, unchanged outcome for losers."""
        import threading
        tid=task['id']; path=f'/tasks/{tid}/status'
        barrier=threading.Barrier(self.workers)

        def request(_):
            try:
                barrier.wait(timeout=10)
                return self.task(path,'POST',worker,{'status':'in_progress'})
            except threading.BrokenBarrierError:
                return Response(0,None,0)

        with cf.ThreadPoolExecutor(max_workers=self.workers) as pool:
            replies=list(pool.map(request,range(self.workers)))
        statuses=Counter(r.status for r in replies)
        suffix = '-' + label if label else ''
        # Never count unavailable responses as a PASS, even when the expected tally matches.
        expected = Counter({200:1,409:self.workers-1})
        responses_ok = None if 0 in statuses else statuses == expected
        a=self.check('race-responses'+suffix,'concurrency','Exactly one concurrent transition accepted',
                     responses_ok,str(dict(statuses)),severity='high')
        b=self.expect('race-state'+suffix,'concurrency','Task status and version changed once',
                      self.task(f'/tasks/{tid}',token=admin),{200},
                      lambda d:d['status']=='in_progress' and d['version']==task['version']+1,
                      severity='high')
        audit_ok=True
        if verify_audit:
            # Eventual consistency: a delayed event is not immediately a defect.
            deadline=time.monotonic()+self.wait
            while True:
                response=self.c.call('audit',f'/audit?task_id={tid}',token=admin)
                rows=response.data if isinstance(response.data,list) else []
                changed=[r for r in rows if r.get('action')=='status_changed']
                if changed or time.monotonic() >= deadline or response.status==0:
                    break
                time.sleep(.5)
            audit_ok=self.expect('race-audit'+suffix,'concurrency',
                                 'Exactly one status_changed event after contest',
                                 response,{200},lambda d:sum(
                                     1 for row in d if row.get('action')=='status_changed')==1,
                                 severity='high')
        return a and b and audit_ok

    def race_suite(self, create, worker, admin):
        """At least 20 rounds; each round uses a new task, never reuse the winner."""
        failed=0
        for i in range(1,self.race_trials+1):
            try:
                task=create(i)
                ok=self.race(task,worker,admin,f'{i:02d}',verify_audit=True)
            except Blocked:
                ok=False
            if not ok: failed+=1
        self.race_stats={'trials':self.race_trials,'workers':self.workers,
                         'failed_trials':failed,'violation_fraction':failed/self.race_trials}
        self.check('race-summary','concurrency','Repeated concurrent claims',
                   failed==0,
                   f'{self.race_trials} trials x {self.workers} concurrent requests; '
                   f'violations {failed}/{self.race_trials} ({failed/self.race_trials:.1%})',
                   severity='high')
        return failed

    def latency(self, count):
        """Read-only measurements: 50+ requests on four HTTP endpoints."""
        endpoints=[('task','/health'),('task','/openapi.json'),
                   ('notification','/health'),('audit','/health')]
        for service,path in endpoints:
            if service not in self.c.urls:
                continue
            samples=[self.c.call(service,path) for _ in range(count)]
            ok=[r.ms for r in samples if r.status==200]
            ordered=sorted(ok)
            p95=ordered[math.ceil(.95*len(ordered))-1] if ordered else None
            median=statistics.median(ok) if ok else None
            key=service+path.replace('/','-')
            self.metrics.append({'service':service,'path':path,'n':count,
                                 'success':len(ok),'median_ms':median,'p95_ms':p95})
            evidence=f'{len(ok)}/{count} HTTP 200; median={median} ms; p95={p95} ms; read-only sequential requests'
            self.check('latency-'+key,'performance',f'Latency {service} {path}',
                       len(ok)==count,evidence)


def report(auditor, output):
    output.mkdir(parents=True,exist_ok=True)
    results=[dataclasses.asdict(x) for x in auditor.results]
    totals=Counter(x['status'] for x in results)
    executed=totals['PASS']+totals['FAIL']
    summary={'run_id':auditor.run_id,'generated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'totals':dict(totals),'pass_fraction':totals['PASS']/executed if executed else None,'http_requests':len(auditor.c.samples),'results':results,'performance':auditor.metrics,'race_stats':auditor.race_stats,'policy_failures':sum(x['status']=='FAIL' and x['category']=='policy' for x in results),'note':'Pass fraction describes executed assertions, not overall security. Strict token revocation is a security-policy check.'}
    (output/'report.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    esc=lambda x:html.escape(str(x))
    rows=''.join('<tr class="'+esc(r['status'])+'">'+''.join('<td>'+esc(r[k])+'</td>' for k in ['status','severity','category','id','name','evidence'])+'</tr>' for r in results)
    tiles=''.join(f'<div><small>{x}</small><b>{totals[x]}</b></div>' for x in ['PASS','FAIL','ERROR','SKIP'])
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>BankScope audit</title><style>body{font:15px system-ui;background:#f4f6fa;color:#17233a;margin:0}main{max-width:1300px;margin:auto;padding:36px 24px}h1{font-size:38px;margin-bottom:4px}.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0}.tiles div{background:white;border:1px solid #dce2ec;padding:16px;border-radius:12px}.tiles b{display:block;font-size:30px}table{width:100%;border-collapse:collapse;background:white}td,th{padding:10px;text-align:left;border-bottom:1px solid #e1e6ef}th{background:#e8edf5}.FAIL td:first-child,.ERROR td:first-child{color:#ad1834;font-weight:700}.PASS td:first-child{color:#08724b;font-weight:700}.scroll{overflow:auto}p{color:#526079}</style><main><h1>BankScope</h1><p>External HTTP audit · Homework 6</p>'''+f'<p>Run {esc(auditor.run_id)} · {summary["http_requests"]} HTTP requests</p><div class="tiles">{tiles}</div><p>{esc(summary["note"])}</p><div class="scroll"><table><thead><tr><th>Status</th><th>Severity</th><th>Category</th><th>ID</th><th>Check</th><th>Evidence</th></tr></thead><tbody>{rows}</tbody></table></div></main></html>'
    (output/'report.html').write_text(page,encoding='utf-8')
    print('Reports:',output.resolve(),dict(totals))
    return 2 if totals['ERROR'] else 1 if totals['FAIL'] else 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for service,port in [('task',8001),('notification',8002),('audit',8003)]:
        p.add_argument('--'+service,default=f'http://127.0.0.1:{port}')
    p.add_argument('--full',action='store_true',help='Create test employees/tasks on a disposable lab stack')
    p.add_argument('--confirm-disposable',action='store_true')
    p.add_argument('--admin',default='admin')
    p.add_argument('--wait',type=int,default=12,choices=range(1,61),metavar='1..60')
    p.add_argument('--workers',type=int,default=5,choices=range(5,11),metavar='5..10')
    p.add_argument('--race-trials',type=int,default=20,choices=range(20,101),metavar='20..100')
    p.add_argument('--samples',type=int,default=50,choices=range(50,301),metavar='50..300')
    p.add_argument('--output',type=Path,default=Path('reports')/dt.datetime.now().strftime('%Y%m%d-%H%M%S'))
    a=p.parse_args()
    if a.full and not a.confirm_disposable: p.error('--full requires --confirm-disposable: creates persistent test records')
    try: c=Client({s:getattr(a,s) for s in ('task','notification','audit')})
    except ValueError as e: p.error(str(e))
    auditor=Auditor(c,a.wait,a.workers,a.race_trials)
    try:
        auditor.baseline()
        auditor.latency(a.samples)
        if a.full:
            pw=os.environ.get('BANKSCOPE_ADMIN_PASSWORD') or getpass.getpass('Test admin password: ')
            auditor.full(a.admin,pw)
        else: auditor.skip('full','Authenticated stateful scenarios','Enable --full on disposable stack')
    except Blocked as e:
        auditor.skip('blocked','Remaining dependent scenarios',str(e))
    except (Exception, KeyboardInterrupt) as e:
        auditor.check('runtime','execution','Audit interrupted',None,type(e).__name__)
    return report(auditor,a.output)


if __name__=='__main__': sys.exit(main())
