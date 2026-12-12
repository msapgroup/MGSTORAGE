import tempfile,time
from pathlib import Path
from unittest.mock import patch
import storage as s
with tempfile.TemporaryDirectory() as tmp:
 s.HOME=Path(tmp);s.CFG=s.HOME/'settings.json'
 p=s.HOME/'builds';p.mkdir();s.root=lambda d:p
 v=dict(drive='',backup='',days=0,latest=3,repos=['org/app','org/site'])
 s.store(v)
 def create(n,r='org/app'):
    f=p/f"MG-{r.replace('/','-')}-release-{n}.zip"
    f.write_bytes(b'zip')
    s.write(s.HOME/f'file-{n}.json',dict(name=f.name,drive='',created=time.time(),digest=s.hash_archive(f)[0]))
    return f
 a=[create(i) for i in range(6,0,-1)]
 b=create(7,'org/site')
 pin=s.HOME/'keep-6';pin.touch()
 other=p/'MG-other-20.zip';other.touch()
 rows=s.inventory(v,p)
 assert set(s.cleanup_plan(rows,True))=={a[-1].name,a[-2].name}
 s.run(v,'cleanup')
 assert all(f.exists() for f in a[:4]+[b,other]) and not a[-1].exists()
 assert s.read(s.HOME/'retention-result.json')['bytes_freed']==6
 assert (s.HOME/'removed-2').exists()
 v['latest']=0;s.store(v)
 assert not s.cleanup_plan(s.inventory(v,p),True)
 plan=s.cleanup_plan(s.inventory(v,p),False,[b.name,a[0].name,other.name])
 assert list(plan)==[b.name]
 (s.HOME/'keep-7').touch()
 s.run(dict(v,_plan=plan,_expired=False),'manualcleanup')
 assert b.exists()
 (s.HOME/'keep-7').unlink()
 with patch.object(s,'archive_folder',side_effect=OSError):
    s.retention(dict(v,archive_mode='network'),p,plan,False)
    assert b.exists()
 s.run(dict(v,_plan=plan,_expired=False),'manualcleanup')
 assert not b.exists() and all(f.exists() for f in a[:4]+[other])
 plan=s.cleanup_plan(s.inventory(v,p),False)
 a[1].write_bytes(b'changed')
 s.retention(v,p,plan,False)
 assert a[1].exists() and a[0].exists() and other.exists()
 s.restore_settings(dict(v,latest=3,days=1))
 assert not s.cleanup_enabled(s.read(s.CFG))
 print('Build cleanup safety tests passed')
