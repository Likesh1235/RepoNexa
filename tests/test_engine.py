import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Engine, Options, PushError, normalize_remote

def git(cwd,*args):
    p=subprocess.run(['git',*args],cwd=cwd,capture_output=True,text=True,check=True)
    return p.stdout.strip()

class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.remote=self.root/'remote.git'
        self.project=self.root/'project'
        self.project.mkdir()
        git(self.root,'init','--bare','--initial-branch=main',str(self.remote))
        (self.project/'app.py').write_text('print("hello")\n')
        self.logs=[]
        self.options=Options(str(self.project),str(self.remote),author_name='RepoNexa Tests',author_email='test@example.invalid')
    def tearDown(self):
        self.tmp.cleanup()
    def push(self):
        return Engine(self.options,self.logs.append,allow_local=True).push()
    def seed(self,name='remote.txt',content='remote'):
        seed=self.root/'seed'
        git(self.root,'clone',str(self.remote),str(seed))
        git(seed,'config','user.name','Seed')
        git(seed,'config','user.email','seed@example.invalid')
        (seed/name).write_text(content)
        git(seed,'add','.')
        git(seed,'commit','-m','Remote update')
        git(seed,'push','origin','main')
        return seed
    def test_initial_push_and_repeated_push(self):
        one=self.push()
        self.assertEqual(one['commit'],git(self.remote,'rev-parse','main'))
        self.assertTrue((self.project/'.gitignore').is_file())
        (self.project/'app.py').write_text('print("updated")\n')
        two=self.push()
        self.assertNotEqual(one['commit'],two['commit'])
        self.assertEqual(two['commit'],git(self.remote,'rev-parse','main'))
        self.assertEqual(two['commit'],self.push()['commit'])
    def test_ignored_file(self):
        (self.project/'.env').write_text('SECRET=1234')
        result=self.push()
        self.assertNotIn('.env',git(self.remote,'ls-tree','-r','--name-only',result['commit']).splitlines())
    def test_token_block(self):
        (self.project/'config.py').write_text('token = "ghp_'+'x'*36+'"')
        with self.assertRaisesRegex(PushError,'Possible credential'):
            self.push()
        self.assertEqual('',git(self.remote,'branch','--list'))
    def test_large_file_block(self):
        with open(self.project/'huge.bin','wb') as f: f.truncate(100*1024*1024)
        with self.assertRaisesRegex(PushError,'too large'):
            self.push()
        self.assertEqual('',git(self.remote,'branch','--list'))
    def test_remote_changes_auto_merge(self):
        self.push()
        self.seed()
        (self.project/'local.txt').write_text('local')
        result=self.push()
        self.assertEqual(result['commit'],git(self.remote,'rev-parse','main'))
        self.assertIn('remote.txt',git(self.remote,'ls-tree','-r','--name-only','main'))
        self.assertIn('local.txt',git(self.remote,'ls-tree','-r','--name-only','main'))
    def test_conflict_stops_and_aborts(self):
        self.push()
        self.seed('app.py','remote edit')
        old=git(self.remote,'rev-parse','main')
        (self.project/'app.py').write_text('local edit')
        with self.assertRaisesRegex(PushError,'conflict'):
            self.push()
        self.assertEqual(old,git(self.remote,'rev-parse','main'))
        self.assertFalse((self.project/'.git'/'MERGE_HEAD').exists())
        self.assertEqual('local edit',(self.project/'app.py').read_text())
    def test_unrelated_histories_requires_opt_in(self):
        self.seed('README.md','hello')
        with self.assertRaisesRegex(PushError,'unrelated'):
            self.push()
        self.options.combine_histories=True
        result=self.push()
        self.assertEqual(result['commit'],git(self.remote,'rev-parse','main'))
        self.assertIn('README.md',git(self.remote,'ls-tree','-r','--name-only','main'))
    def test_wrong_origin_stopped(self):
        self.push()
        other=self.root/'other.git'
        git(self.root,'init','--bare',str(other))
        self.options.remote=str(other)
        with self.assertRaisesRegex(PushError,'different origin'):
            self.push()
        self.assertEqual('',git(other,'branch','--list'))
    def test_wrong_push_url_stopped(self):
        self.push()
        other=self.root/'other.git'
        git(self.root,'init','--bare',str(other))
        git(self.project,'remote','set-url','--push','origin',str(other))
        with self.assertRaisesRegex(PushError,'push URL'):
            self.push()
    def test_existing_history_secret(self):
        git(self.project,'init','-b','main')
        git(self.project,'config','user.name','Test')
        git(self.project,'config','user.email','test@example.invalid')
        (self.project/'key.txt').write_text('ghp_'+'a'*36)
        git(self.project,'add','.')
        git(self.project,'commit','-m','bad')
        (self.project/'key.txt').unlink()
        git(self.project,'add','-A')
        git(self.project,'commit','-m','remove')
        with self.assertRaisesRegex(PushError,'Possible credential'):
            self.push()
        self.assertEqual('',git(self.remote,'branch','--list'))
    def test_remote_deletion_aborted(self):
        self.push()
        seed=self.seed()
        git(seed,'rm','app.py')
        git(seed,'commit','-m','Delete app remotely')
        git(seed,'push','origin','main')
        old=git(self.remote,'rev-parse','main')
        with self.assertRaisesRegex(PushError,'would delete'):
            self.push()
        self.assertEqual(old,git(self.remote,'rev-parse','main'))
        self.assertTrue((self.project/'app.py').exists())
        self.assertFalse((self.project/'.git'/'MERGE_HEAD').exists())
    def test_auto_merge_disabled(self):
        self.push()
        self.seed()
        self.options.auto_merge=False
        with self.assertRaisesRegex(PushError,'Enable safe remote integration'):
            self.push()
        self.assertFalse((self.project/'remote.txt').exists())
    def test_explicit_identity_overrides_existing_git_config(self):
        git(self.project,'init','-b','main')
        git(self.project,'config','user.name','Previous identity')
        git(self.project,'config','user.email','previous@example.invalid')
        self.options.author_name='Correct Author'
        self.options.author_email='correct@example.invalid'
        result=self.push()
        self.assertEqual('Correct Author <correct@example.invalid>',git(self.remote,'show','-s','--format=%an <%ae>',result['commit']))
        self.assertEqual('Correct Author <correct@example.invalid>',git(self.remote,'show','-s','--format=%cn <%ce>',result['commit']))
        self.assertEqual('previous@example.invalid',git(self.project,'config','--get','user.email'))
    def test_identity_preview_matches_config_and_override(self):
        git(self.project,'init','-b','main')
        git(self.project,'config','user.name','Previous identity')
        git(self.project,'config','user.email','previous@example.invalid')
        self.options.author_name=''
        self.options.author_email=''
        default=Engine(self.options,self.logs.append,allow_local=True).identity()
        self.assertEqual(default['author']['email'],'previous@example.invalid')
        self.options.author_name='Correct Author'
        self.options.author_email='correct@example.invalid'
        preview=Engine(self.options,self.logs.append,allow_local=True).identity()
        self.assertEqual(preview['author']['email'],'correct@example.invalid')
        self.assertEqual(preview['source'],'explicit for this push')
    def test_partial_identity_stops(self):
        self.options.author_email=''
        with self.assertRaisesRegex(PushError,'both commit name and email'):
            self.push()
        self.assertEqual('',git(self.remote,'branch','--list'))
    def test_target_validation(self):
        self.assertEqual(normalize_remote('foo/bar'),'https://github.com/foo/bar.git')
        for bad in ('https://github.com@evil.com/foo/bar','https://secret@github.com/foo/bar','https://example.com/foo/bar','https://github.com/foo/bar?token=a','foo/../bar'):
            with self.assertRaises(PushError): normalize_remote(bad)

if __name__ == '__main__':
    unittest.main(verbosity=2)
