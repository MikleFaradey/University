"""Offline unit tests for the disposable Docker experiment launcher."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.run_live_experiments import (
    API_ROLE_GUARD, SERVICE_CLOSED_GUARD, make_copy, patch_exact, main,
)


class TestMutantWorkspace(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.source=self.base/'Homework_6'
        self.api=self.source/'services/task/app/api.py'
        self.services=self.source/'services/task/app/services.py'
        self.api.parent.mkdir(parents=True)
        self.api.write_text('before\n'+API_ROLE_GUARD+'after\n',encoding='utf-8')
        self.services.write_text('before\n'+SERVICE_CLOSED_GUARD+'after\n',encoding='utf-8')
        (self.source/'docker-compose.yml').write_text('services: {}\n')
        (self.source/'.env.example').write_text('TASK_PORT=8001\nNOTIFICATION_PORT=8002\nAUDIT_PORT=8003\nJWT_SECRET=placeholder\nSERVICE_API_KEY=placeholder\nBOOTSTRAP_ADMIN_PASSWORD=placeholder\nNOTIFICATION_URL=foo\nAUDIT_URL=bar\n')
        (self.source/'.env').write_text('never copy me')

    def test_isolated_copy_and_guards(self):
        for name in ('baseline','role','closed'):
            cloned=self.base/name
            config=make_copy(self.source,cloned,name)
            self.assertNotIn('never copy me',(cloned/'.env').read_text())
            self.assertNotIn('placeholder',(cloned/'.env').read_text())
            self.assertEqual(len(config),3)
            api=(cloned/'services/task/app/api.py').read_text()
            svc=(cloned/'services/task/app/services.py').read_text()
            self.assertEqual(API_ROLE_GUARD in api,name!='role')
            self.assertEqual(SERVICE_CLOSED_GUARD in svc,name!='closed')
        self.assertIn(API_ROLE_GUARD,self.api.read_text())
        self.assertIn(SERVICE_CLOSED_GUARD,self.services.read_text())

    def test_refuses_unrecognized_source(self):
        (self.api).write_text('def outbox():pass')
        with self.assertRaises(ValueError): make_copy(self.source,self.base/'bad','role')
        (self.base/'baseline').mkdir()
        with self.assertRaises(FileExistsError): make_copy(self.source,self.base/'baseline','baseline')

    def test_safe_cli_guard(self):
        with self.assertRaises(SystemExit) as e:main(['--homework6',str(self.source)])
        self.assertEqual(e.exception.code,2)
        with self.assertRaises(SystemExit) as e:main(['--homework6',str(self.source),'--confirm-disposable','--samples','4'])
        self.assertEqual(e.exception.code,2)
        with patch('scripts.run_live_experiments.shutil.which',return_value=None):
            with self.assertRaises(SystemExit) as e:main(['--homework6',str(self.source),'--confirm-disposable'])
            self.assertEqual(e.exception.code,2)

if __name__=='__main__':unittest.main()
