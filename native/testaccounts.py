from unittest.mock import Mock
from pathlib import Path
import tempfile,time
import storage as s
with tempfile.TemporaryDirectory() as d:
 s.HOME=Path(d);s.CFG=s.HOME/'settings';s.TOKEN=s.HOME/'token';s.AUTH=s.HOME/'auth';s.write(s.AUTH,dict(deadline=0))
 s.protect=lambda b,x:b
 v=dict(repos=[],days=0,drive='',backup='',sync_schedule=0)
 s.store(v)
 s.api=lambda route,secret:dict(login=secret) if route=='user' else {}
 for user in ['Alice','bob']:
    x=s.repo_input(v,'website, reports, team/project, Website',user)
    assert x['repos']==[user+'/website',user+'/reports','team/project']
    assert s.repo_input(x,'',user)==x
    assert s.repo_label(user+'/website',x['repos'])=='website'
 assert s.repo_label('team/project',['team/project','else/project'])=='team/project'
 a=s.App.__new__(s.App);a.pending={};a.active=None;a.busy=False;a.status=Mock();a.view='GitHub';a.logged=True;a.refresh=Mock();a.show=Mock();a.last=time.time();a.next=float('inf');a.w=Mock();a.addButton=Mock();a.events={};a.repoTree=Mock()
 s.messagebox=Mock()
 def submit(names,token):
    a.job('link',dict(s.read(s.CFG),_input=names),token)
    a.worker.join(3);a.tick()
 submit('website, reports','Alice')
 assert s.read(s.CFG)['repos']==['Alice/website','Alice/reports']
 a.show.assert_called_once_with('GitHub')
 submit('team/project',None)
 assert s.read(s.CFG)['repos']==['Alice/website','Alice/reports','team/project']
 saved=s.read(s.CFG);a.show.reset_mock()
 submit('invalid/name/extra',None)
 assert s.read(s.CFG)==saved and not a.show.called
 print('Two accounts, shorthand, mixed owners, duplicates, add/retain, successful form reset and failed test passed')
