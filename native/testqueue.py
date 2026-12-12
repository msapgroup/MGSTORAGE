import storage as s,tempfile,time,threading
from unittest.mock import Mock
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
 s.HOME=Path(tmp);s.CFG=s.HOME/'settings';s.AUTH=s.HOME/'admin';s.TOKEN=s.HOME/'token';s.TOKEN.touch()
 s.write(s.AUTH,dict(deadline=0))
 v=dict(repos=['owner/first'],days=0,drive='',backup='',sync_schedule=0)
 s.store(v)
 a=s.App.__new__(s.App);a.pending={};a.active=None;a.busy=False;a.status=Mock();a.view='GitHub';a.logged=True;a.refresh=Mock();a.show=Mock();a.last=time.time();a.w=Mock();a.addButton=Mock();a.events={};a.repoTree=Mock()
 pause=threading.Event();calls=[]
 def run(v,m,t,report):
    calls.append((m,list(v['repos'])))
    if m=='sync':pause.wait(2);report('owner/first','OK')
    if m=='discover':s.store(dict(v,repos=['owner/first','owner/second']))
    return 'OK'
 s.run=run
 a.job('sync',v);assert a.job('discover',v)
 assert not a.job('discover',v)
 assert a.job('sync',v)
 assert not a.job('sync',v)
 assert list(a.pending)==['discover','sync']
 pause.set()
 for _ in range(200):
    time.sleep(.01);a.tick()
    if not a.busy and not a.pending:break
 print(calls)
 assert [x[0] for x in calls]==['sync','discover','sync'] and len(calls[-1][1])==2
 assert not a.busy and not a.pending
 s.messagebox=Mock()
 def fail(*args):raise ValueError('Offline')
 s.run=fail
 a.job('discover',v);a.job('sync',v)
 time.sleep(.05);a.tick()
 assert not a.pending and not a.busy
 print('Busy handling, deduplication, expanded sync and discovery failure passed')
