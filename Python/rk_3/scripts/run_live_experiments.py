#!/usr/bin/env python3
"""Run three *real* isolated Homework_6 Docker stacks, report mutations and outages.

This orchestrator is intentionally not an audit oracle: it only starts/stops
private synthetic stacks and invokes audit.py as an external HTTP client.
No production stack or existing Homework_6 tree is modified.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


API_ROLE_GUARD = '''def outbox(request: Request, user: Actor = Depends(actor)):
    if user.role!="admin":
        raise HTTPException(status_code=403,detail="Admin role required")
'''
SERVICE_CLOSED_GUARD = '''            if before["status"] in ("done","rejected"):
                self.fail(409, "Closed tasks cannot be edited")
'''


def patch_exact(file: Path, needle: str, replacement: str) -> None:
    text=file.read_text(encoding='utf-8')
    n=text.count(needle)
    if n!=1:
        raise ValueError(f'Unsafe mutation refused: {file.name}, expected one matching guard, found {n}')
    file.write_text(text.replace(needle,replacement,1),encoding='utf-8')


def make_copy(source: Path, destination: Path, mutation: str, ports=(18101,18102,18103)) -> dict:
    """Use a fresh directory, independent Docker project and synthetic credentials."""
    if destination.exists():
        raise FileExistsError(f'Refusing to overwrite {destination}')
    if not (source/'docker-compose.yml').is_file() or not (source/'.env.example').is_file():
        raise FileNotFoundError('Provide the Homework_6 folder containing docker-compose.yml and .env.example')
    shutil.copytree(source,destination,ignore=shutil.ignore_patterns(
        '.env','*.db','*.sqlite','*.sqlite3','__pycache__','.pytest_cache','.git','.venv','.coverage','htmlcov'))
    task=destination/'services/task/app'
    if mutation=='role':
        patch_exact(task/'api.py',API_ROLE_GUARD,
                    'def outbox(request: Request, user: Actor = Depends(actor)):\n')
    elif mutation=='closed':
        patch_exact(task/'services.py',SERVICE_CLOSED_GUARD,'')
    elif mutation!='baseline':
        raise ValueError('Unknown mutation')
    raw=(destination/'.env.example').read_text(encoding='utf-8')
    secret={'JWT_SECRET':secrets.token_urlsafe(40),'SERVICE_API_KEY':secrets.token_urlsafe(40),
            'BOOTSTRAP_ADMIN_PASSWORD':secrets.token_urlsafe(25)}
    changes={'TASK_PORT':str(ports[0]),'NOTIFICATION_PORT':str(ports[1]),
             'AUDIT_PORT':str(ports[2]),'NOTIFICATION_URL':f'http://notification:{ports[1]}',
             'AUDIT_URL':f'http://audit:{ports[2]}',**secret}
    lines=[]
    for line in raw.splitlines():
        key=line.partition('=')[0]
        if key in changes:
            line=f'{key}={changes[key]}'
        lines.append(line)
    (destination/'.env').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return secret


def http_json(url, method='GET', token=None, body=None, timeout=5):
    headers={'Accept':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    raw=None
    if body is not None:
        raw=json.dumps(body).encode('utf-8')
        headers['Content-Type']='application/json'
    req=urllib.request.Request(url,data=raw,headers=headers,method=method)
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            return response.status,json.load(response)
    except urllib.error.HTTPError as error:
        try:data=json.loads(error.read())
        except ValueError:data={}
        return error.code,data


def docker(project,folder,*args,log=None):
    cmd=['docker','compose','-p',project,*args]
    result=subprocess.run(cmd,cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                          text=True,timeout=240,check=False)
    if log is not None:
        with Path(log).open('a',encoding='utf-8') as fp:
            fp.write(f'\n> docker compose -p {project} {" ".join(args)}\n{result.stdout[-7000:]}\n')
    if result.returncode!=0:
        raise RuntimeError(f'Docker compose failed (exit {result.returncode}): {result.stdout[-1200:]}')


def wait_healthy(base,seconds=120):
    deadline=time.monotonic()+seconds
    for _ in range(seconds*2):
        try:
            if all(http_json(url+'/health',timeout=2)[0]==200 for url in base.values()):return
        except (OSError,ValueError,TimeoutError):pass
        if time.monotonic()>deadline:break
        time.sleep(.5)
    raise TimeoutError('Generated disposable stack did not become healthy')


def outage_experiment(project, folder, base, admin_password, service, record_log=None):
    """Create and verify a new task while a downstream service is stopped."""
    taskurl=base['task']
    status,login=http_json(taskurl+'/auth/login-json','POST',body={'login':'admin','password':admin_password})
    if status!=200:raise RuntimeError('Cannot log in to disposable stack')
    token=login['access_token']
    status,deps=http_json(taskurl+'/departments',token=token)
    if status!=200 or not deps:raise RuntimeError('No departments in new stack')
    created={}
    try:
        docker(project,folder,'stop',service,log=record_log)
        status,created=http_json(taskurl+'/tasks','POST',token=token,
                                 body={'title':f'outage-{service}-{secrets.token_hex(4)}',
                                       'to_department':deps[0]['id'],'priority':'high'},timeout=12)
        create_code=status
        tid=created.get('id')
        if tid:
            get_code,task=http_json(taskurl+f'/tasks/{tid}',token=token)
        else:
            get_code,task=0,{}
    finally:
        docker(project,folder,'start',service,log=record_log)
    wait_healthy(base,seconds=100)
    retry_status,_=http_json(taskurl+'/outbox/retry','POST',token=token,body={})
    deadline=time.monotonic()+25
    delivered=False
    while time.monotonic()<deadline and tid:
        target=base[service]
        url=target+(f'/audit?task_id={tid}' if service=='audit' else '/notifications?limit=500')
        code,rows=http_json(url,token=token)
        if code==200 and isinstance(rows,list) and any(row.get('task_id')==tid for row in rows):
            delivered=True;break
        time.sleep(.5)
    return {'service':service,'create_status_during_outage':create_code,
            'read_back_status':get_code,'persisted':get_code==200 and task.get('id')==tid,
            'retry_status_after_recovery':retry_status,'event_seen_after_recovery':delivered,
            'passed':create_code==201 and get_code==200 and delivered and retry_status==200}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--homework6',type=Path,required=True,help='Local source of Python/Homework_6')
    parser.add_argument('--confirm-disposable',action='store_true',help='Required: creates and deletes isolated stacks')
    parser.add_argument('--output',type=Path,default=Path('docs/experiments/live'))
    parser.add_argument('--samples',type=int,default=50)
    parser.add_argument('--race-trials',type=int,default=20)
    args=parser.parse_args(argv)
    if not args.confirm_disposable:parser.error('Explicit --confirm-disposable required')
    if args.samples<50 or args.race_trials<20:parser.error('Minimum: --samples 50 and --race-trials 20')
    if shutil.which('docker') is None:parser.error('Docker Compose v2 required (not installed on this computer)')
    src=args.homework6.resolve()
    root=args.output.resolve()
    if root.exists():parser.error('Output directory must not already exist')
    root.mkdir(parents=True)
    base={'task':'http://127.0.0.1:18101','notification':'http://127.0.0.1:18102','audit':'http://127.0.0.1:18103'}
    cases=[]
    with tempfile.TemporaryDirectory(prefix='bankscope-disposable-') as scratch:
      for mutation in ('baseline','role','closed'):
        case=root/mutation; folder=Path(scratch)/f'isolated_{mutation}'
        case.mkdir()
        secrets_config=make_copy(src,folder,mutation)
        project='bankscope-'+mutation+'-'+secrets.token_hex(3)
        docker_log=case/'docker.log'
        try:
            docker(project,folder,'up','--build','-d',log=docker_log)
            wait_healthy(base)
            cmd=[sys.executable,str(Path(__file__).resolve().parents[1]/'audit.py'),
                 '--task',base['task'],'--notification',base['notification'],'--audit',base['audit'],
                 '--full','--confirm-disposable','--workers','5','--race-trials',str(args.race_trials),
                 '--samples',str(args.samples),'--wait','20','--output',str(case/'auditor')]
            env=os.environ.copy();env['BANKSCOPE_ADMIN_PASSWORD']=secrets_config['BOOTSTRAP_ADMIN_PASSWORD']
            finished=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                     text=True,timeout=600,check=False)
            (case/'auditor_console.txt').write_text(finished.stdout,encoding='utf-8')
            summary=json.loads((case/'auditor/report.json').read_text(encoding='utf-8'))
            expected_id={'baseline':'closed-patch','role':'admin-only','closed':'closed-patch'}[mutation]
            result={x['id']:x['status'] for x in summary['results']}
            case_data={'scenario':mutation,'exit_status':finished.returncode,
                       'totals':summary['totals'], 'race_stats':summary.get('race_stats'),
                       'latency':summary.get('performance'), 'revocation_notification':result.get('revocation-notification'),
                       'mutant_detection': result.get(expected_id) if mutation!='baseline' else None}
            if mutation=='baseline':
                case_data['outage_notification']=outage_experiment(project,folder,base,secrets_config['BOOTSTRAP_ADMIN_PASSWORD'],'notification',docker_log)
                case_data['outage_audit']=outage_experiment(project,folder,base,secrets_config['BOOTSTRAP_ADMIN_PASSWORD'],'audit',docker_log)
            cases.append(case_data)
            (case/'result.json').write_text(json.dumps(case_data,indent=2,ensure_ascii=False),encoding='utf-8')
        finally:
            docker(project,folder,'down','--volumes','--remove-orphans',log=docker_log)
            # Never include temporary secrets or copied .env in deliverables.
            (folder/'.env').unlink(missing_ok=True)
            shutil.rmtree(folder,ignore_errors=True)
    found=sum(x.get('mutant_detection')=='FAIL' for x in cases if x['scenario']!='baseline')
    rec={'generated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'source':'real local isolated Docker copies',
         'cases':cases,'mutants_detected':found,'mutants_total':2,'recall':found/2,
         'notes':'Baseline strict JWT revocation is a known independent policy FAIL; original Homework_6 source was not edited.'}
    (root/'comparison.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf-8')
    markdown='# Результаты экспериментов на изолированных стендах\n\n'
    markdown+='| Стенд | PASS | FAIL | Обнаружение дефекта |\n|---|---:|---:|---|\n'
    for case in cases:
        markdown+=f"| {case['scenario']} | {case['totals'].get('PASS',0)} | {case['totals'].get('FAIL',0)} | {case['mutant_detection'] or '—'} |\n"
    markdown+=f'\nОбнаружено мутантов: **{found}/2**. Данные в JSON и HTML подкреплены живыми HTTP-запросами в отдельных стендах.\n'
    (root/'COMPARISON.md').write_text(markdown,encoding='utf-8')
    print('Saved live observations:',root)
    return 0 if found==2 and all(x['race_stats']['trials']>=20 for x in cases) else 1

if __name__=='__main__':sys.exit(main())
