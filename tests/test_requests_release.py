import unittest,os,sys
from unittest.mock import patch,Mock
from pathlib import Path
from subprocess import CompletedProcess
from contextlib import redirect_stdout
from io import StringIO
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import update_requests as u
from scripts import aws_release as r
class TestRelease(unittest.TestCase):
 def setUp(self):
    self.account='123456789012'
    self.answer=self.account
    self.input=dict(Function='f',TableName='data',UserPool='users',Website='url',Repository='repo',ActiveDigest='sha256:'+'2'*64)
    self.digest='sha256:'+'a'*64
    self.deployed={**self.input,'ActiveDigest':self.digest}
    self.deploy=Mock(return_value=self.deployed)
    self.chk=Mock()
    self.calls=[]
    self.stack=Mock(return_value=self.input)
 def aws(self,*args):
    if args[0]=='sts': return dict(Account=self.account)
    if args[:2]==('ecr','describe-images'):return {'imageDetails':[{'imageDigest':self.digest}]}
    self.fail(args)
 def shell(self,args,**kw):
    self.calls.append(args)
    if 'buildx' in args:
        self.assertIn('linux/amd64',args)
        self.assertTrue((kw['cwd']/'frontend/out/index.html').exists())
        self.assertTrue((kw['cwd']/'frontend/out/request.html').exists())
        self.assertTrue((kw['cwd']/'backend/wintershield/intake.py').exists())
        self.assertFalse((kw['cwd']/'wintershield_reset.py').exists())
        self.assertTrue(any('strict-origin' in p.read_text() for p in (kw['cwd']/'frontend/out/_next/static/chunks/app').glob('page*.js')))
    return CompletedProcess(args,0,stdout=b'mock')
 def do(self,*flags):
    with patch.object(u,'load_release',return_value=r),patch.object(u,'verify_inbox') as verify,patch.object(u.shutil,'which',return_value='aws'),patch.object(r,'stack',self.stack),patch.object(r,'aws',side_effect=self.aws),patch.object(r,'deploy',self.deploy),patch.object(r,'check',self.chk),patch.object(u,'docker_ready',return_value=True),patch.object(u.sys,'argv',['update_requests.py',*flags]),patch('builtins.input',return_value=self.answer),patch.object(u.subprocess,'run',side_effect=self.shell),redirect_stdout(StringIO()):
        u.main()
        if not flags: verify.assert_called_once_with("url")
        else: verify.assert_not_called()
 def test_deploy(self):
    self.do()
    self.deploy.assert_called_once_with(self.digest)
    self.chk.assert_called_once_with(self.deployed)
    self.assertIn('push',self.calls[-1])
 def test_check(self):
    self.do('--check')
    self.assertEqual(self.calls,[])
    self.deploy.assert_not_called()
 def test_cancel(self):
    self.answer=''
    with self.assertRaisesRegex(RuntimeError,'Cancelled'):self.do()
    self.assertFalse(self.calls)
 def test_stack_mismatch(self):
    self.stack.side_effect=[self.input,self.deployed]
    with self.assertRaisesRegex(RuntimeError,'changed'):self.do()
    self.deploy.assert_not_called()
 def test_missing(self):
    self.input.pop('Function')
    with self.assertRaisesRegex(RuntimeError,'existing'):self.do()
    self.assertFalse(self.calls)
 def test_changed_pool(self):
    self.deployed['UserPool']='other'
    with self.assertRaisesRegex(RuntimeError,'stack output'):self.do()
    self.chk.assert_not_called()
if __name__=='__main__':unittest.main(verbosity=2)
