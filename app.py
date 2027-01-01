"""RepoNexa local web dashboard. All Git operations run on the user's PC."""
from __future__ import annotations
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import secrets
import re
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import webbrowser

from engine import Engine, Options, PushError, normalize_remote, redact
from diagnose import advice, local_ai

ROOT=Path(__file__).resolve().parent
WEB=ROOT/'web'
TOKEN=secrets.token_urlsafe(32)
LOCK=threading.RLock()
STATE={'status':'idle','busy':False,'ai_busy':False,'logs':[],'result':None,'error':None,'history':[],'step':0,'ai':None}
MAX_LOG=300

def time_now(): return datetime.now().strftime('%H:%M:%S')

def log(message):
    message=redact(str(message))
    step=None
    for key,n in [('Checking repository',1),('Target branch',1),('Checking tracked',2),('Created a local commit',3),('Fetching remote',3),('Checking outgoing',4),('Pushing to',4),('Verified remote',5)]:
        if key.lower() in message.lower(): step=n
    with LOCK:
        STATE['logs'].append({'time':time_now(),'text':message})
        STATE['logs']=STATE['logs'][-MAX_LOG:]
        if step: STATE['step']=max(step,STATE['step'])

def snapshot():
    with LOCK:
        return json.loads(json.dumps(STATE))

def text_field(payload,key,default='',limit=4096):
    val=payload.get(key,default)
    if not isinstance(val,str) or len(val)>limit or '\0' in val: raise PushError(f'Invalid {key}.')
    return val.strip()

def bool_field(payload,key,default=False):
    val=payload.get(key,default)
    if not isinstance(val,bool): raise PushError(f'Invalid {key}.')
    return val

def options(payload):
    folder=text_field(payload,'folder')
    remote=text_field(payload,'remote')
    if not folder or not remote: raise PushError('Choose a local project folder and enter a GitHub repository.')
    remote=normalize_remote(remote)
    return Options(folder=folder,remote=remote,message=text_field(payload,'message','Update project',1000),
        branch=text_field(payload,'branch',limit=256),author_name=text_field(payload,'name',limit=200),
        author_email=text_field(payload,'email',limit=320),create_private=bool_field(payload,'create'),
        combine_histories=bool_field(payload,'combine'),auto_merge=bool_field(payload,'merge',True),
        ignore=bool_field(payload,'ignore',True))

def inspect_project(payload):
    o=options(payload)
    e=Engine(o,log=lambda _:None)
    exists=e.inspect()
    data={'initialized':exists,'repo':e.remote,'folder':str(e.folder),'branch':o.branch or 'auto','files':[],'count':0,'scope':'changed files','identity':e.identity()}
    if exists:
        e.in_progress()
        _, branch,_=e.cmd('symbolic-ref','--quiet','--short','HEAD',check=False)
        data['branch']=o.branch or branch or 'detached'
        # Read-only preview; no staging, no network. Name-status can contain unusual paths.
        raw=e.cmd('status','--porcelain=v1','-z','--untracked-files=normal',binary=True)[1].decode('utf-8','replace')
        items=[x for x in raw.split('\0') if x]
        files=[]; skip=False
        for item in items:
            if skip: skip=False; continue
            files.append({'status':item[:2].strip(),'path':item[3:]})
            if 'R' in item[:2] or 'C' in item[:2]: skip=True
        data['count']=len(files);data['files']=files[:30]
        _, origin,_=e.cmd('remote','get-url','origin',check=False)
        if origin:
            try: same=normalize_remote(origin).lower()==e.remote.lower()
            except PushError: same=False
            if not same: data['warning']='Existing origin differs from the selected repository; push will stop safely.'
    else:
        entries=[]
        for child in sorted(e.folder.iterdir(),key=lambda x:x.name.lower()):
            if child.name in ('.git','.venv','venv','node_modules','__pycache__'): continue
            entries.append({'status':'NEW','path':child.name+('/' if child.is_dir() else '')})
        data['count']=len(entries);data['files']=entries[:30];data['scope']='top-level items (before ignore rules)'
    return data

def start_push(o):
    with LOCK:
        if STATE['busy'] or STATE['ai_busy']: raise PushError('Another operation is currently running.')
        STATE.update(status='running',busy=True,logs=[],result=None,error=None,step=0,ai=None)
    log('Starting RepoNexa smart push')
    def run():
        result=None; err=None
        try:
            result=Engine(o,log=log).push()
            log('Remote commit verified. Push complete.')
        except Exception as exc:
            err=redact(str(exc));log('Stopped safely: '+err);log(advice(err))
        finally:
            with LOCK:
                STATE.update(status='success' if result else 'error',busy=False,result=result,error=err)
                if result: STATE['step']=5
                STATE['history'].insert(0,{'time':time_now(),'repo':normalize_remote(o.remote).removesuffix('.git'),
                    'status':'success' if result else 'stopped','branch':result['branch'] if result else (o.branch or 'auto'),
                    'commit':result['commit'][:12] if result else '', 'error':err})
                STATE['history']=STATE['history'][:30]
    threading.Thread(target=run,daemon=True).start()

def tools_status():
    git=shutil.which('git');gh=shutil.which('gh')
    version='Not installed'
    if git:
        try: version=subprocess.run([git,'--version'],capture_output=True,text=True,timeout=5).stdout.strip().removeprefix('git version ') or 'Installed'
        except (OSError,subprocess.TimeoutExpired):version='Installed'
    return {'git':bool(git),'version':version,'gh':bool(gh)}

def github_identity():
    """Return a privacy-preserving identity from an explicitly requested CLI account lookup."""
    gh=shutil.which('gh')
    if not gh:
        raise PushError('GitHub CLI is not installed. Enter the email shown in GitHub Settings → Emails manually.')
    try:
        p=subprocess.run([gh,'api','user','--jq','{id,login,name}'],capture_output=True,text=True,timeout=20)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise PushError('Could not read the signed-in GitHub CLI account. Try again or enter your identity manually.') from exc
    if p.returncode:
        raise PushError('GitHub CLI is not signed in. Use GitHub sign-in or enter your GitHub-linked email manually.')
    try:
        account=json.loads(p.stdout)
        login=account['login'];uid=account['id']
        if not isinstance(uid,int) or uid<=0 or not isinstance(login,str) or not re.fullmatch(r'[A-Za-z0-9-]+',login): raise ValueError()
    except (ValueError,KeyError,TypeError) as exc:
        raise PushError('GitHub did not return a valid account identity.') from exc
    name=account.get('name') or login
    if not isinstance(name,str) or any(c in name for c in '\r\n<>'):name=login
    return {'login':login,'name':name.strip() or login,'email':f'{uid}+{login}@users.noreply.github.com'}

def login():
    gh=shutil.which('gh')
    if not gh: raise PushError('Install GitHub CLI first, or use Git Credential Manager in Git for Windows.')
    if os.name!='nt': raise PushError('The guided sign-in terminal is available on Windows. Sign in with GitHub CLI on this platform.')
    subprocess.Popen(['cmd.exe','/k','gh auth login --hostname github.com --git-protocol https --web && gh auth setup-git'],creationflags=subprocess.CREATE_NEW_CONSOLE)
    return {'message':'GitHub sign-in opened. Finish authentication in that window.'}

def pick_folder():
    try:
        p=subprocess.run([sys.executable,str(ROOT/'picker.py')],capture_output=True,text=True,timeout=180)
    except subprocess.TimeoutExpired: raise PushError('Folder picker timed out; try again or paste the folder path.')
    if p.returncode: raise PushError('Native folder picker unavailable. Paste the full local folder path into the field.')
    return {'folder':p.stdout.strip()}

def explain():
    with LOCK:
        if STATE['busy'] or STATE['ai_busy'] or not STATE['error']: raise PushError('No completed error available to explain.')
        STATE['ai_busy']=True;STATE['ai']=None;err=STATE['error']
    def worker():
        try:
            model, answer=local_ai(err); msg={'model':model,'text':answer}
        except Exception as exc: msg={'model':'Unavailable','text':redact(str(exc))}
        with LOCK:
            STATE['ai']=msg;STATE['ai_busy']=False
    threading.Thread(target=worker,daemon=True).start()

class Handler(BaseHTTPRequestHandler):
    server_version='RepoNexa'
    def log_message(self,*args): pass
    def send_data(self,body,status=200,ctype='application/json; charset=utf-8'):
        if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers();self.wfile.write(body)
    def valid_host(self):
        return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
    def authorized(self):
        origin=self.headers.get('Origin')
        return self.valid_host() and (not origin or origin==f'http://127.0.0.1:{self.server.server_port}') and secrets.compare_digest(self.headers.get('X-RepoNexa-Token',''),TOKEN)
    def do_GET(self):
        path=urlsplit(self.path).path
        if not self.valid_host(): return self.send_data({'error':'Invalid host'},403)
        if path=='/':
            return self.send_data((WEB/'index.html').read_text(encoding='utf8').replace('__SESSION_TOKEN__',TOKEN).encode(),ctype='text/html; charset=utf-8')
        if path in ('/styles.css','/app.js','/logo.svg'):
            types={'/styles.css':'text/css; charset=utf-8','/app.js':'application/javascript; charset=utf-8','/logo.svg':'image/svg+xml'}
            return self.send_data((WEB/path[1:]).read_bytes(),ctype=types[path])
        if not self.authorized(): return self.send_data({'error':'Unauthorized'},403)
        if path=='/api/state': return self.send_data(snapshot())
        if path=='/api/tools': return self.send_data(tools_status())
        return self.send_data({'error':'Unknown endpoint'},404)
    def do_POST(self):
        if not self.authorized(): return self.send_data({'error':'Unauthorized'},403)
        if self.headers.get('Content-Type','').split(';')[0]!='application/json': return self.send_data({'error':'JSON required'},415)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=32768: return self.send_data({'error':'Invalid payload size'},400)
            p=json.loads(self.rfile.read(n))
            if not isinstance(p,dict): raise PushError('Invalid payload.')
            route=urlsplit(self.path).path
            if route=='/api/inspect': return self.send_data(inspect_project(p))
            if route=='/api/pick': return self.send_data(pick_folder())
            if route=='/api/login': return self.send_data(login())
            if route=='/api/github-identity': return self.send_data(github_identity())
            if route=='/api/push': start_push(options(p)); return self.send_data({'ok':True},202)
            if route=='/api/explain': explain();return self.send_data({'ok':True},202)
            return self.send_data({'error':'Unknown endpoint'},404)
        except (PushError,ValueError,OSError) as exc: return self.send_data({'error':redact(str(exc))},400)
        except Exception as exc: return self.send_data({'error':redact(str(exc))},500)

def create_server(port=0):
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)

def main():
    parser=argparse.ArgumentParser(description='Launch the RepoNexa dashboard.')
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--port',type=int,default=0)
    args=parser.parse_args()
    server=create_server(args.port)
    url=f'http://127.0.0.1:{server.server_port}/'
    print(f'RepoNexa running on {url}\nKeep this window open while using the app.',flush=True)
    if not args.no_browser: threading.Timer(0.6,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=='__main__':main()
