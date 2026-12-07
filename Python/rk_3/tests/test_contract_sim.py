"""Purely simulated API contract for unit tests; never call these live results."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import audit
from audit import Auditor, Response, Client, report


class SimStand:
    urls={'task':'http://127.0.0.1:8001','notification':'http://127.0.0.1:8002','audit':'http://127.0.0.1:8003'}
    def __init__(self, no_role_check=False, no_closed_check=False):
        self.samples=[]; self.lock=threading.RLock()
        self.no_role_check=no_role_check; self.no_closed_check=no_closed_check
        self.users={'admin':{'id':1,'role':'admin','department_id':1,'is_active':True,'password':'adminpw'}}
        self.tasks={}; self.events={}; self.notes=[]; self.comments={}; self.tid=0

    def reply(self, service, status, data):
        self.samples.append((service,status,2))
        return Response(status,data,2.0)

    def call(self,service,path,method='GET',token=None,body=None):
        with self.lock:
            return self._call(service,path,method,token,body)

    def _call(self,service,path,method,token,body):
        ret=lambda status,data: self.reply(service,status,data)
        actor=next((x for name,x in self.users.items() if token=='tk-'+name),None)
        if path == '/health':return ret(200,{'status':'ok','service':service})
        if path == '/openapi.json':
            d={
             'task':['/auth/login-json','/tasks','/tasks/{task_id}/status','/employees'],
             'notification':['/notifications','/events'],
             'audit':['/audit','/events']}
            paths={x:{'get':{}} for x in d[service]}
            if service=='audit': paths['/events']={'post':{}}
            return ret(200,{'paths':paths})
        if path=='/events' and method=='POST':return ret(403,{'detail':'unauthorized'})
        if service=='task' and path=='/auth/login-json':
            user=self.users.get(body['login'])
            if user and body['password']==user['password'] and user['is_active']:
                return ret(200,{'access_token':'tk-'+body['login']})
            return ret(401,{'detail':'incorrect credentials'})
        if not actor:return ret(401,{'detail':'unauthorized'})
        if service=='task' and not actor['is_active']:return ret(401,{'detail':'disabled'})
        if service=='task' and path=='/auth/me':return ret(200,actor.copy())
        if service=='task' and path=='/departments':
            return ret(200,[{'id':i,'name':str(i)} for i in range(1,5)])
        if service=='task' and path=='/employees' and method=='POST':
            if actor['role']!='admin':return ret(403,{})
            self.users[body['login']]={'id':len(self.users)+1,'department_id':body['department_id'],
                   'role':body['role'],'password':body['password'],'is_active':True}
            return ret(201,{'id':len(self.users)})
        if service=='task' and path.startswith('/employees/') and path.endswith('/state'):
            uid=int(path.split('/')[2])
            for name,user in self.users.items():
                if user['id']==uid:user['is_active']=body['is_active'];return ret(200,user.copy())
            return ret(404,{})
        if service=='task' and path=='/outbox' and method=='GET':
            if actor['role']!='admin' and not self.no_role_check:return ret(403,{})
            return ret(200,[])
        if service=='task' and path=='/outbox/retry':return ret(200,{'delivered':0})
        if service=='task' and path=='/tasks' and method=='POST':
            if (not isinstance(body.get('title'),str) or not (2 <= len(body['title']) <=200)
                or not isinstance(body.get('to_department'),int) or body['to_department'] <=0
                or body.get('priority') not in ('low','medium','high','critical')
                or not isinstance(body.get('description',''),str) or len(body.get('description',''))>10000
                or (body.get('deadline') is not None)):
                return ret(422,{})
            self.tid+=1; t={'id':self.tid,'status':'new','version':1,'title':body['title'],
                            'to_department':body['to_department'],'assignee':body.get('assignee'),
                            'author_id':actor['id']}
            self.tasks[self.tid]=t
            self.events[self.tid]=[{'action':'task_created','event_id':f'e{self.tid}-created'}]
            self.notes.append({'task_id':self.tid,'event_type':'task_created'})
            return ret(201,t.copy())
        if service=='task' and path=='/tasks' and method=='GET':
            vis=[t.copy() for t in self.tasks.values() if actor['role']=='admin' or
                 actor['id']==t['author_id'] or actor['department_id']==t['to_department']]
            return ret(200,vis)
        if service=='task' and path.startswith('/tasks/'):
            parts=path.split('/')
            if not parts[2].isdecimal():return ret(404,{})
            tid=int(parts[2]); t=self.tasks.get(tid)
            if not t:return ret(404,{})
            if actor['role']!='admin' and actor['id']!=t['author_id'] and actor['department_id']!=t['to_department']:
                return ret(403,{'detail':'not visible'})
            if len(parts)==3 and method=='GET':return ret(200,t.copy())
            if len(parts)==3 and method=='PATCH':
                if t['status'] in ('done','rejected') and not self.no_closed_check:return ret(409,{})
                t['title']=body['title'];t['version']+=1
                return ret(200,t.copy())
            if len(parts)==4 and parts[3]=='comments' and method=='GET':return ret(200,self.comments.get(tid,[]))
            if len(parts)==4 and parts[3]=='transfer':
                t['to_department']=body['to_department'];t['status']='new';t['assignee']=None;t['version']+=1
                return ret(200,t.copy())
            if len(parts)==4 and parts[3]=='status':
                old=t['status'];target=body['status']
                if (old,target) not in {('new','in_progress'),('in_progress','on_review'),('on_review','done'),('in_progress','rejected')}:
                    return ret(409,{})
                if target=='in_progress' and actor['department_id']!=t['to_department']:return ret(403,{})
                if target in ('on_review','rejected') and actor['department_id']!=t['to_department']:return ret(403,{})
                if target=='done' and actor['id']!=t['author_id']:return ret(403,{})
                if target=='rejected' and not body.get('comment'):return ret(422,{})
                t['status']=target;t['version']+=1
                self.events[tid].append({'action':'status_changed','event_id':f'e{tid}-{t["version"]}'})
                if target=='rejected':self.comments[tid]=[{'text':body['comment']}]
                return ret(200,t.copy())
        if service=='audit' and path.startswith('/audit'):
            if actor['role']!='admin':return ret(403,{})
            if '?task_id=' in path:
                tid=int(path.split('task_id=')[1].split('&')[0]);return ret(200,self.events.get(tid,[]).copy())
            return ret(200,[])
        if service=='notification' and path.startswith('/notifications'):
            if actor['role']=='admin':return ret(200,self.notes.copy())
            # This deliberately preserves the known revocation policy violation.
            if '?department=' in path:return ret(200,[])
            return ret(200,[])
        return ret(404,{'detail':'not found'})


class TestExtended(unittest.TestCase):
    def test_baseline_and_latency_metrics(self):
        c=SimStand();a=Auditor(c)
        a.baseline();a.latency(50)
        self.assertEqual(len(a.metrics),4)
        self.assertTrue(all(x['n']==50 and x['median_ms']==2 and x['p95_ms']==2 for x in a.metrics))
        self.assertTrue(all(x.status=='PASS' for x in a.results))

    def test_full_contract_and_policy_detection(self):
        c=SimStand();a=Auditor(c,wait=1,workers=5,race_trials=20)
        a.full('admin','adminpw')
        found={x.id:x.status for x in a.results}
        self.assertEqual(found['revocation-notification'],'FAIL')
        self.assertEqual(found['revocation-task'],'PASS')
        self.assertEqual(found['race-summary'],'PASS')
        self.assertEqual(a.race_stats['trials'],20)
        self.assertEqual(a.race_stats['failed_trials'],0)
        self.assertTrue(all(x.status=='PASS' for x in a.results if x.category!='policy'))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(report(a,Path(d)),1)
            output=json.loads((Path(d)/'report.json').read_text())
            self.assertEqual(output['policy_failures'],1)
            self.assertEqual(output['race_stats']['trials'],20)

    def test_mutant_access_guard_detected(self):
        c=SimStand(no_role_check=True);a=Auditor(c,workers=5,race_trials=20,wait=1)
        a.full('admin','adminpw')
        found={x.id:x.status for x in a.results}
        self.assertEqual(found['admin-only'],'FAIL')

    def test_mutant_closed_task_guard_detected(self):
        c=SimStand(no_closed_check=True);a=Auditor(c,workers=5,race_trials=20,wait=1)
        a.full('admin','adminpw')
        found={x.id:x.status for x in a.results}
        self.assertEqual(found['closed-patch'],'FAIL')
        self.assertEqual(found['unchanged-closed'],'FAIL')

    def test_event_timeout_and_unavailable(self):
        class Empty:
            samples=[];urls={}
            def call(self,service,path,method='GET',token=None,body=None):
                return Response(0,None,1) if service=='audit' else Response(200,[],1)
        a=Auditor(Empty(),wait=1)
        a.events(10,'admin',4)
        self.assertEqual([x.status for x in a.results],['ERROR','FAIL'])

    def test_p95_nearest_rank_on_partial_success(self):
        class Slow:
            urls={'task':'http://127.0.0.1:8001'};samples=[]
            def __init__(self):self.n=0
            def call(self,*args):
                self.n+=1;return Response(500 if self.n==50 else 200,{},float(self.n))
        a=Auditor(Slow())
        a.latency(50)
        self.assertEqual(a.metrics[0]['p95_ms'],47.0)
        self.assertEqual(a.metrics[0]['median_ms'],25.0)
        self.assertEqual(a.results[0].status,'FAIL')

    def test_report_empty_and_pass(self):
        c=SimStand();a=Auditor(c)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(report(a,Path(d)),0)
            a.check('a','unit','true',True)
            self.assertEqual(report(a,Path(d)),0)

    def test_client_bad_json_timeout_and_blocked(self):
        for url in ('https://127.0.0.1','http://localhost:8001','http://127.0.0.1/path','http://a:b@127.0.0.1'):
            with self.assertRaises(ValueError):Client({'task':url})
        c=Client({'task':'http://127.0.0.1:1'},timeout=.1)
        self.assertEqual(c.call('task','/health').status,0)
        a=Auditor(c)
        with self.assertRaises(audit.Blocked):a.require('x','unit','unavailable',Response(0,None,1),{200})

    def test_cli_safe_guard_and_defaults(self):
        with patch('sys.argv',['audit.py','--full']):
            with self.assertRaises(SystemExit) as e:audit.main()
            self.assertEqual(e.exception.code,2)
        with patch('sys.argv',['audit.py','--samples','4']):
            with self.assertRaises(SystemExit) as e:audit.main()
            self.assertEqual(e.exception.code,2)
        with patch('sys.argv',['audit.py','--task','https://example.org']):
            with self.assertRaises(SystemExit) as e:audit.main()
            self.assertEqual(e.exception.code,2)
        with tempfile.TemporaryDirectory() as d,patch('sys.argv',['audit.py','--output',d]),patch('audit.Client',lambda urls:SimStand()):
            self.assertEqual(audit.main(),0)
            self.assertTrue((Path(d)/'report.json').exists())

if __name__=='__main__':unittest.main()
