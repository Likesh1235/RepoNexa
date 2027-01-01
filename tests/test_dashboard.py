"""HTTP security tests plus an optional real Chromium UI integration test."""
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
from engine import Engine, Options

def git(cwd,*args):
    return subprocess.run(['git',*args],cwd=cwd,check=True,capture_output=True,text=True).stdout.strip()

class Dashboard(unittest.TestCase):
    def setUp(self):
        with app.LOCK:
            app.STATE.update(status='idle',busy=False,ai_busy=False,logs=[],result=None,error=None,history=[],step=0,ai=None)
        self.server=app.create_server()
        self.url=f'http://127.0.0.1:{self.server.server_port}'
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=1)
    def request(self,path,data=None,token=True,extra=None):
        headers={'X-RepoNexa-Token':app.TOKEN} if token else {}
        if extra:headers.update(extra)
        body=None
        if data is not None:headers['Content-Type']='application/json';body=json.dumps(data).encode()
        with urlopen(Request(self.url+path,data=body,headers=headers),timeout=10) as r:return r.status,r.read()
    def test_auth_and_origin(self):
        with self.assertRaises(HTTPError) as ctx:self.request('/api/state',token=False)
        self.assertEqual(ctx.exception.code,403)
        with self.assertRaises(HTTPError) as ctx:self.request('/api/push',{},extra={'Origin':'https://example.invalid'})
        self.assertEqual(ctx.exception.code,403)
        self.assertEqual(self.request('/api/state')[0],200)
    def test_dashboard_and_static_assets(self):
        status,html=self.request('/')
        self.assertEqual(status,200)
        self.assertIn(b'RepoNexa',html);self.assertIn(app.TOKEN.encode(),html)
        for name in ('/app.js','/styles.css','/logo.svg'):self.assertEqual(self.request(name)[0],200)
    def test_invalid_push(self):
        with self.assertRaises(HTTPError) as ctx:self.request('/api/push',{'folder':'','remote':''})
        self.assertEqual(ctx.exception.code,400)
    @patch('app.shutil.which',return_value='gh')
    @patch('app.subprocess.run')
    def test_github_identity_returns_noreply_not_private_email(self,run,which):
        run.return_value=subprocess.CompletedProcess([],0,json.dumps({'login':'ExampleUser','id':12345,'name':'Example User','email':'private@example.com'}),'')
        status,body=self.request('/api/github-identity',{})
        result=json.loads(body)
        self.assertEqual(status,200)
        self.assertEqual(result['email'],'12345+ExampleUser@users.noreply.github.com')
        self.assertNotIn('private@example.com',body.decode())
    @patch('app.shutil.which',return_value='gh')
    @patch('app.subprocess.run')
    def test_github_identity_signed_out_fallback(self,run,which):
        run.return_value=subprocess.CompletedProcess([],1,'','not authenticated')
        with self.assertRaises(HTTPError) as ctx:self.request('/api/github-identity',{})
        self.assertEqual(ctx.exception.code,400)
    def test_http_push_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);remote=root/'remote.git';folder=root/'project';folder.mkdir()
            git(root,'init','--bare','--initial-branch=main',str(remote))
            (folder/'demo.txt').write_text('Git test')
            def fixture(opts,log=print):
                return Engine(replace(opts,remote=str(remote)),log=log,allow_local=True)
            with patch('app.Engine',fixture):
                payload={'folder':str(folder),'remote':'test-user/test-repo','message':'Publish test','name':'Test','email':'test@example.invalid'}
                _, inspected=self.request('/api/inspect',payload)
                self.assertFalse(json.loads(inspected)['initialized'])
                self.assertEqual(json.loads(inspected)['identity']['author']['email'],'test@example.invalid')
                self.assertEqual(self.request('/api/push',payload)[0],202)
                for _ in range(100):
                    result=json.loads(self.request('/api/state')[1])
                    if not result['busy']: break
                    time.sleep(.1)
                self.assertEqual(result['status'],'success',result)
                self.assertEqual(result['result']['commit'],git(remote,'rev-parse','main'))
                self.assertEqual('test@example.invalid',git(remote,'show','-s','--format=%ae','main'))
                self.assertEqual(len(result['history']),1)
    def test_browser_push_workflow(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:self.skipTest('Playwright optional development dependency')
        browser_path=os.environ.get('REPONEXA_TEST_CHROMIUM') or '/usr/bin/chromium'
        if not Path(browser_path).is_file():self.skipTest('Chromium development test executable unavailable')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);remote=root/'remote.git';folder=root/'project';folder.mkdir()
            git(root,'init','--bare','--initial-branch=main',str(remote))
            (folder/'demo.txt').write_text('RepoNexa integration test\n')
            def fixture_engine(opts,log=print):
                # The production app is GitHub-only; tests redirect it to a disposable local Git remote.
                return Engine(replace(opts,remote=str(remote)),log=log,allow_local=True)
            with patch('app.Engine',fixture_engine),sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=browser_path,headless=True,args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':1440,'height':1000})
                errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
                page.goto(self.url)
                page.get_by_role('heading',name='Ship with confidence.').wait_for()
                page.locator('#folder').fill(str(folder))
                page.locator('#remote').fill('test-owner/test-repo')
                page.locator('#inspect').click()
                page.get_by_text('New local repository',exact=True).wait_for()
                page.locator('#advanced summary').click()
                page.locator('#name').fill('Test User');page.locator('#email').fill('test@example.invalid')
                page.locator('#advanced summary').click()
                page.locator('#push').click()
                page.get_by_text('Remote commit verified. Push complete.',exact=False).wait_for(timeout=30000)
                self.assertEqual(git(remote,'rev-parse','main'),git(folder,'rev-parse','HEAD'))
                self.assertEqual('test@example.invalid',git(remote,'show','-s','--format=%ae','main'))
                page.locator('#theme').click();self.assertEqual(page.locator('html').get_attribute('data-theme'),'light')
                page.locator('[data-view=history]').first.click();page.get_by_role('heading',name='Push history.').wait_for()
                self.assertIn('Verified',page.locator('#history-list').inner_text())
                self.assertEqual(errors,[])
                browser.close()

if __name__=='__main__':unittest.main(verbosity=2)
