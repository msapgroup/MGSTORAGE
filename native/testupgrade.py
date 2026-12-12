from pathlib import Path
import tempfile,upgrade as u,storage as s
from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp);stage=root/'stage';stage.mkdir()
 home=root/'ServiceData';home.mkdir()
 assert u.check(stage,'prepare')==u.check(stage,'verify')==0
 (home/'ready').touch()
 assert u.check(stage,'prepare')==24
 auth=home/'admin.json'
 s.write(auth,s.account('changed password!'))
 old=auth.read_bytes()
 token=home/'github.bin';token.write_bytes(b'protected')
 bundle=root/'bundle';(bundle/'runtime').mkdir(parents=True)
 exe=bundle/'runtime'/'python.exe';exe.write_bytes(b'sample')
 def locked(path):raise PermissionError()
 assert not u.wait_idle(bundle,0,locked)
 with patch.object(u,'wait_idle',return_value=False):assert u.check(stage,'prepare')==23
 assert u.check(stage,'prepare')==0
 bundle.rename(root/'previous-bundle');stage.rename(bundle)
 assert u.check(bundle,'verify')==0
 a=s.read(auth)
 assert s.password('changed password!',a['salt'])==a['hash']
 assert s.password('mgstorage',a['salt'])!=a['hash']
 assert auth.read_bytes()==old and token.read_bytes()==b'protected'
 assert u.check(bundle,'prepare')==0
 s.write(auth,s.account('unexpected change'))
 assert u.check(bundle,'verify')==24
 print('Upgrade checks passed')
