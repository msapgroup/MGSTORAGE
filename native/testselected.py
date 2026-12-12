import storage as s,tempfile,time
from pathlib import Path
from unittest.mock import Mock
with tempfile.TemporaryDirectory() as d:
 s.HOME=Path(d);s.CFG=s.HOME/'settings.json';s.AUTH=s.HOME/'admin.json';s.TOKEN=s.HOME/'github.bin';s.TOKEN.touch()
 s.write(s.AUTH,dict(deadline=0))
 v=dict(drive='',backup='',days=0,repos=['org/a','org/b','org/c'],sync_schedule=120)
 s.store(v);before=s.CFG.read_bytes()
 s.protect=lambda *a:b'sample';s.root=lambda g:s.HOME
 calls=[]
 def artifacts(repo,token):
    calls.append(repo);return []
 s.artifacts=artifacts
 a=s.App.__new__(s.App);a.pending={};a.active=None;a.busy=False;a.status=Mock();a.view='Dashboard';a.logged=True;a.refresh=Mock();a.show=Mock();a.last=time.time();a.w=Mock();a.events={};a.next=time.time()+800
 when=a.next
 for bad in [[],['org/d']]:
    try:s.selected_config(v,bad);assert False
    except ValueError:pass
 assert a.job('selected',s.selected_config(v,['org/b']))
 a.worker.join(3);a.tick()
 assert calls==['org/b'] and list(a.events)==['org/b'] and a.next==when
 a.busy=True;a.active='backup'
 assert a.job('selected',s.selected_config(v,['org/a','org/c']))
 s.OUT.put(('backup','ok'));a.tick();a.worker.join(3);a.tick()
 assert calls==['org/b','org/a','org/c'] and s.CFG.read_bytes()==before and a.next==when
 s.pause_github()
 try:a.job('selected',s.selected_config(v,['org/a']));assert False
 except ValueError:pass
 print('Single, multiple, queued, invalid and disconnected selection passed')
