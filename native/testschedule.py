import storage as s,tempfile,math
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock
now=datetime(2026,12,12,13,30).timestamp()
v=dict(drive='',backup='',repos=['a/b'],days=0)
assert s.due(v,now)==now+900
with tempfile.TemporaryDirectory() as d:
 s.HOME=Path(d);s.CFG=s.HOME/'settings.json';s.TOKEN=s.HOME/'token';s.TOKEN.touch()
 for x in [0,1,15,47,1440,'02:00','23:59']:
    s.store(dict(v,sync_schedule=x));cfg=s.read(s.CFG);assert s.settings(cfg)['sync_schedule']==x
    t=s.due(cfg,now)
    if x==0:assert math.isinf(t)
    elif isinstance(x,int):assert t==now+x*60
    else:
        assert datetime.fromtimestamp(t).strftime('%H:%M')==x and now<t<=now+86400
        assert s.due(cfg,now,True)==t
 for x in [-1,1441,'24:00','16:60',None,True]:
    try:s.settings(dict(v,sync_schedule=x));assert False
    except ValueError:pass
 s.AUTH=s.HOME/'auth';s.write(s.AUTH,dict(deadline=0))
 app=s.App.__new__(s.App);app.logged=True;app.busy=False;app.last=s.time.time();app.next=0;app.job=Mock();app.w=Mock()
 s.drives=lambda:{'test':'ok'}
 for x in (0,5):
    s.write(s.CFG,dict(v,drive='test',sync_schedule=x));app.tick()
    assert app.job.call_count==int(x>0)
 print('Schedule and timer checks passed')
