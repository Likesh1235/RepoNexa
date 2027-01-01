"""Safe, deterministic Git automation. No shell execution or AI-generated commands."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import os
import re
import shutil
import subprocess
from urllib.parse import urlsplit

class PushError(RuntimeError):
    pass

class GitError(PushError):
    pass

IGNORE = """# RepoNexa: common build products and local credentials
.env
.env.*
!.env.example
!.env.sample
*.pem
*.key
*.p12
*.pfx
credentials.json
service-account*.json
__pycache__/
*.py[cod]
.venv/
venv/
node_modules/
dist/
build/
.next/
.pytest_cache/
.DS_Store
Thumbs.db
.idea/
"""
LIMIT = 100 * 1024 * 1024
SECRET_NAME = re.compile(r'(^|/)(?:\.env(?:\.[^/]+)?|credentials\.json|service-account[^/]*\.json|id_(?:rsa|ed25519)|[^/]+\.(?:pem|key|p12|pfx))$', re.I)
SAFE_ENV = {'.env.example', '.env.sample', '.env.template'}
SECRET_PATTERNS = [
    re.compile(rb'-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----'),
    re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9_]{30,}|github_pat_[A-Za-z0-9_]{30,})\b'),
    re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    re.compile(rb'\bAIza[0-9A-Za-z_-]{35}\b'),
    re.compile(rb'\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b'),
    re.compile(rb'(?i)(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)\s*[:=]\s*["\'][^"\'\r\n]{12,}["\']'),
]
NAME = re.compile(r'^[A-Za-z0-9_.-]+$')

@dataclass
class Options:
    folder: str
    remote: str
    message: str = 'Update project'
    branch: str = ''
    author_name: str = ''
    author_email: str = ''
    create_private: bool = False
    combine_histories: bool = False
    ignore: bool = True
    auto_merge: bool = True

def normalize_remote(value: str) -> str:
    value = value.strip()
    if re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', value):
        value = 'https://github.com/' + value
    if value.startswith('git@github.com:'):
        value = 'https://github.com/' + value.split(':', 1)[1]
    parts = urlsplit(value)
    components = parts.path.strip('/').split('/')
    if parts.scheme != 'https' or parts.netloc.lower() != 'github.com' or parts.query or parts.fragment or len(components) != 2:
        raise PushError('Enter a GitHub repository URL or owner/repository. Do not include a token.')
    owner, repo = components
    if repo.endswith('.git'):
        repo = repo[:-4]
    if not all(NAME.fullmatch(i) and i not in {'.', '..'} for i in (owner, repo)):
        raise PushError('Invalid GitHub owner or repository name.')
    return f'https://github.com/{owner}/{repo}.git'

def redact(msg: str) -> str:
    # Never show a credential-bearing URL or known token.
    msg = re.sub(r'https?://[^/\s@]+@', 'https://[redacted]@', msg)
    for pattern in SECRET_PATTERNS:
        msg = pattern.sub(b'[redacted]', msg.encode('utf-8', errors='replace')).decode('utf-8', errors='replace')
    return msg

class Engine:
    def __init__(self, options: Options, log=print, *, allow_local=False):
        self.o = options
        self.log = lambda line: log(redact(str(line)))
        self.folder = Path(options.folder).expanduser().resolve()
        self.allow_local = allow_local
        self.remote = str(Path(options.remote).resolve()) if allow_local else normalize_remote(options.remote)
        self.env = dict(os.environ, GIT_TERMINAL_PROMPT='0', LC_ALL='C', GIT_MERGE_AUTOEDIT='no')
        # Prevent inherited repository overrides from redirecting work elsewhere.
        for key in ('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_COMMON_DIR','GIT_OBJECT_DIRECTORY','GIT_ALTERNATE_OBJECT_DIRECTORIES'):
            self.env.pop(key, None)

    def cmd(self, *args, check=True, timeout=180, binary=False):
        try:
            p = subprocess.run(['git', '-c', 'core.quotepath=false', *args], cwd=self.folder,
                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        except FileNotFoundError:
            raise PushError('Git is not installed. Install Git for Windows and reopen RepoNexa.')
        except subprocess.TimeoutExpired:
            raise PushError('Git took too long. Check your network or authentication, then retry.')
        if check and p.returncode:
            err = (p.stderr + p.stdout).decode('utf-8', 'replace').strip()
            raise GitError(redact(err or f'Git exited with code {p.returncode}.'))
        return p.returncode, p.stdout if binary else p.stdout.decode('utf-8','surrogateescape').strip(), p.stderr.decode('utf-8','replace').strip()

    def git(self, *args):
        return self.cmd(*args)[1]

    def lines(self, *args):
        return self.cmd(*args, binary=True)[1].decode('utf-8','surrogateescape').split('\0')

    def inspect(self):
        if not self.folder.is_dir():
            raise PushError('Choose an existing project folder.')
        if not shutil.which('git'):
            raise PushError('Install Git for Windows first: https://git-scm.com/download/win')
        if self.folder == Path(self.folder.anchor) or self.folder == Path.home().resolve():
            raise PushError('Choose a specific project folder, not your entire drive or home folder.')
        rc, cwd, _ = self.cmd('rev-parse', '--show-toplevel', check=False)
        if rc == 0 and Path(cwd).resolve() != self.folder:
            raise PushError('This is inside another Git repository. Select its root or move the project.')
        if rc and (self.folder / '.git').exists():
            raise PushError('An existing .git directory could not be opened. Check repository ownership and permissions.')
        return rc == 0

    def remote_refs(self):
        rc, out, err = self.cmd('ls-remote', '--symref', self.remote, 'HEAD', 'refs/heads/*', check=False)
        if rc:
            if self.o.create_private and not self.allow_local and ('not found' in err.lower() or 'repository not found' in err.lower()):
                self.create_repo()
                return self.git('ls-remote', '--symref', self.remote, 'HEAD', 'refs/heads/*')
            raise PushError(redact(err) + '\nCheck the repo URL and sign in using Git Credential Manager or GitHub CLI.')
        return out

    def create_repo(self):
        if not shutil.which('gh'):
            raise PushError('Creating a new repository requires GitHub CLI. Install it or create an empty private repo on github.com first.')
        repo = self.remote.removeprefix('https://github.com/').removesuffix('.git')
        self.log(f'Creating private GitHub repository {repo}...')
        try:
            p = subprocess.run(['gh','repo','create',repo,'--private'], cwd=self.folder, env=self.env, capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired:
            raise PushError('Repository creation timed out. Check GitHub before retrying.')
        if p.returncode:
            raise PushError(redact(p.stderr or p.stdout) + '\nSign in to GitHub CLI and check permissions.')

    def identity(self, require=False):
        """Resolve explicit operation-only identity or Git's actual default identity."""
        name = self.o.author_name.strip()
        email = self.o.author_email.strip()
        if bool(name) != bool(email):
            raise PushError('Fill in both commit name and email to override the current Git identity.')
        if name and email:
            if any(ch in name for ch in '\r\n<>') or not re.fullmatch(r'[^\s<>@]+@[^\s<>@]+', email):
                raise PushError('Enter a valid commit name and email, preferably your GitHub-provided noreply address.')
            # Scope to this engine instance and its child Git processes. Do not change Git config.
            self.env.update(GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email,
                            GIT_COMMITTER_NAME=name, GIT_COMMITTER_EMAIL=email)
        def resolve(kind):
            rc, value, _ = self.cmd('var', f'GIT_{kind}_IDENT', check=False)
            m = re.fullmatch(r'(.+) <([^<>]+)> \d+ [+-]\d{4}', value)
            return {'name':m.group(1), 'email':m.group(2)} if rc == 0 and m else None
        author = resolve('AUTHOR')
        committer = resolve('COMMITTER')
        if require and (not author or not committer):
            raise PushError('Git commit identity is missing. Enter both your name and GitHub-linked email in Advanced options.')
        return {'author':author, 'committer':committer, 'source':'explicit for this push' if name else 'existing Git identity'}

    def ensure_identity(self):
        identity = self.identity(require=True)
        author = identity['author']
        self.log(f"Commit author: {author['name']} <{author['email']}> ({identity['source']}). GitHub contribution attribution depends on this email.")

    def check_name(self, name):
        if Path(name).name.lower() in SAFE_ENV:
            return
        if SECRET_NAME.search(name.replace('\\','/')):
            raise PushError(f'Possible secret or private key: {name}. Remove it from Git or ignore it before pushing.')

    def scan_data(self, name, data, size):
        self.check_name(name)
        if size >= LIMIT:
            raise PushError(f'File is too large for ordinary GitHub Git: {name} ({size / (1024*1024):.1f} MiB). Use Git LFS or exclude it intentionally.')
        if any(p.search(data) for p in SECRET_PATTERNS):
            raise PushError(f'Possible credential detected in {name}. Remove the secret and rotate it if exposed. No push was made.')

    def check_worktree(self):
        self.log('Checking tracked and unignored files for size and possible credentials...')
        for name in dict.fromkeys(self.lines('ls-files','-z','--cached','--others','--exclude-standard')):
            if not name: continue
            path = self.folder / name
            if path.is_symlink():
                self.check_name(name)
                if not path.resolve().is_relative_to(self.folder):
                    raise PushError(f'Symlink points outside the project: {name}. Review it before publishing.')
                continue
            if path.is_dir() and (path / '.git').exists():
                raise PushError(f'Nested Git repository: {name}. Review submodule setup before publishing.')
            if not path.is_file():
                continue
            size = path.stat().st_size
            self.check_name(name)
            if size >= LIMIT:
                self.scan_data(name,b'',size)
            self.scan_data(name,path.read_bytes(),size)

    def check_history(self, branch, remote_ref):
        self.log('Checking outgoing Git history (including previously committed files)...')
        args = ['rev-list','--objects','HEAD']
        if remote_ref:
            args += ['--not', remote_ref]
        objects = self.git(*args)
        for line in objects.splitlines():
            oid, _, name = line.partition(' ')
            if not name:
                continue
            _, typ, _ = self.cmd('cat-file','-t',oid)
            if typ != 'blob':
                continue
            size = int(self.git('cat-file','-s',oid))
            self.check_name(name)
            if size >= LIMIT:
                self.scan_data(name,b'',size)
            data = self.cmd('cat-file','blob',oid,binary=True)[1]
            self.scan_data(name,data,size)

    def in_progress(self):
        for f in ('MERGE_HEAD','CHERRY_PICK_HEAD','REVERT_HEAD','rebase-merge','rebase-apply','sequencer'):
            p = Path(self.git('rev-parse','--git-path',f))
            if not p.is_absolute(): p = self.folder / p
            if p.exists():
                raise PushError('A Git merge/rebase/cherry-pick is already in progress. Finish or abort it first; RepoNexa will not overwrite it.')
        if self.git('ls-files','-u'):
            raise PushError('Unresolved merge conflicts exist. Resolve them before RepoNexa.')

    def synchronize(self, ref, target):
        self.log(f'Fetching remote branch {target}...')
        self.git('fetch','--no-tags',self.remote,f'refs/heads/{target}:{ref}')
        if self.cmd('merge-base','--is-ancestor',ref,'HEAD',check=False)[0] == 0:
            self.log('Local history already includes remote changes.')
            return
        if not self.o.auto_merge:
            raise PushError('Remote contains changes not in your project. Enable safe remote integration if you want to merge, or review in GitHub first.')
        if self.cmd('merge-base','HEAD',ref,check=False)[0] != 0:
            if not self.o.combine_histories:
                raise PushError('Local and remote histories are unrelated. If this is an intentionally initialized GitHub repo, select Combine unrelated histories and retry.')
            extra = ['--allow-unrelated-histories']
        else:
            extra = []
        self.log('Integrating remote changes safely (no force push)...')
        try:
            # Stage merge first, making it possible to reject unexpected file removal.
            self.git('merge','--no-commit','--no-ff','--no-edit',*extra,ref)
            removed = self.git('diff','--cached','--no-renames','--name-only','--diff-filter=D')
            if removed:
                self.git('merge','--abort')
                raise PushError('Remote integration would delete local tracked files. It was aborted to protect your project:\n'+removed)
            self.git('commit','--no-edit')
            self.log('Remote integration committed; no tracked local files removed.')
        except GitError as e:
            _, merge_head, _ = self.cmd('rev-parse','--verify','MERGE_HEAD',check=False)
            if merge_head:
                rc, _, err = self.cmd('merge','--abort',check=False)
                if rc:
                    raise PushError('Merge conflicts detected; automatic abort failed. Your original commits remain. Review Git status.\n'+err)
            raise PushError('Remote changes conflict with your project. Automatic merge was stopped; your local commit remains safe. Review conflicts manually.\n'+str(e))

    def push(self):
        exists = self.inspect()
        self.log('Checking repository and GitHub connection...')
        if exists:
            self.in_progress()
            _, current, _ = self.cmd('symbolic-ref','--quiet','--short','HEAD',check=False)
            if not current:
                raise PushError('Detached HEAD. Switch to a named branch in Git before pushing.')
            _, configured, _ = self.cmd('remote','get-url','origin',check=False)
            if configured:
                try:
                    same = (str(Path(configured).resolve()) == self.remote if self.allow_local else normalize_remote(configured).lower() == self.remote.lower())
                except PushError:
                    same = False
                if not same:
                    raise PushError('This project already has a different origin. RepoNexa will not replace it. Check the repository URL.')
                push_urls = self.git('remote','get-url','--push','--all','origin').splitlines()
                try:
                    verified = [str(Path(u).resolve()) == self.remote if self.allow_local else normalize_remote(u).lower() == self.remote.lower() for u in push_urls]
                except PushError:
                    verified = []
                if len(verified) != 1 or not all(verified):
                    raise PushError('The configured origin push URL differs from your selected repo. RepoNexa will not send to a different destination.')
        else:
            current = ''
        refs = self.remote_refs()
        remote_default = next((line.split()[1].removeprefix('refs/heads/') for line in refs.splitlines() if line.startswith('ref: refs/heads/')), '')
        target = self.o.branch.strip() or current or remote_default or 'main'
        if self.cmd('check-ref-format','--branch',target,check=False)[0] or target.startswith('-') or target == 'HEAD':
            raise PushError('Invalid branch name.')
        self.log(f'Target branch: {target}')
        if not exists:
            self.git('init','-b',target)
            current = target
            self.log('Initialized local Git repository.')
        self.ensure_identity()
        if self.o.ignore and not (self.folder / '.gitignore').exists():
            (self.folder / '.gitignore').write_text(IGNORE,encoding='utf-8')
            self.log('Created standard .gitignore; existing files are not deleted.')
        self.check_worktree()
        self.git('add','-A','--','.')
        rc, _, _ = self.cmd('diff','--cached','--quiet',check=False)
        if rc == 1:
            if not self.o.message.strip():
                raise PushError('Enter a commit message.')
            self.git('commit','-m',self.o.message.strip())
            self.log('Created a local commit.')
        elif rc:
            raise GitError('Could not inspect staged changes.')
        if self.cmd('rev-parse','--verify','HEAD',check=False)[0]:
            raise PushError('No files to commit.')
        if not self.cmd('remote','get-url','origin',check=False)[1]:
            self.git('remote','add','origin',self.remote)
        push_urls = self.git('remote','get-url','--push','--all','origin').splitlines()
        try:
            valid_destinations = [str(Path(u).resolve()) == self.remote if self.allow_local else normalize_remote(u).lower() == self.remote.lower() for u in push_urls]
        except PushError:
            valid_destinations = []
        if len(valid_destinations) != 1 or not all(valid_destinations):
            raise PushError('Origin push destination does not match your selected repository.')
        ref = f'refs/remotes/reponexa-target/{target}'
        existing_target = any(line.endswith('\trefs/heads/'+target) for line in refs.splitlines())
        if existing_target:
            self.synchronize(ref,target)
        self.check_history(target,ref if existing_target else None)
        self.log('Pushing to GitHub...')
        rc, out, err = self.cmd('push','--porcelain','-u','origin',f'HEAD:refs/heads/{target}',check=False,timeout=300)
        if rc and ('non-fast-forward' in err+out or 'fetch first' in err+out):
            self.log('Remote changed during push. Retrying once after safe synchronization.')
            self.synchronize(ref,target)
            self.check_history(target,ref)
            self.git('push','--porcelain','-u','origin',f'HEAD:refs/heads/{target}')
        elif rc:
            raise PushError(redact(err+'\n'+out)+'\nCheck GitHub access, branch protection, authentication or Git LFS requirements. Your commit is safe locally.')
        remote_sha = self.git('ls-remote',self.remote,f'refs/heads/{target}').split()
        local_sha = self.git('rev-parse','HEAD')
        if not remote_sha or remote_sha[0] != local_sha:
            raise PushError('Push returned successfully, but the remote branch could not be verified. Check GitHub.')
        self.log(f'Verified remote commit {local_sha[:12]}.')
        return {'branch':target,'commit':local_sha,'repo':self.remote.removesuffix('.git')}
