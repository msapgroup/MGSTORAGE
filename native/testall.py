import storage as s,tempfile
from pathlib import Path
from unittest.mock import Mock
with tempfile.TemporaryDirectory() as d:
 s.HOME=Path(d);s.TOKEN=s.HOME/'token';s.CFG=s.HOME/'settings'
 s.protect=lambda x,y:x;s.TOKEN.write_bytes(b'saved')
 s.root=lambda x:s.HOME
 v=dict(drive='',backup='',days=0,repos=['MSAPGROUP/Repo0'])
 def api(route,t):
    assert t=='saved'
    if route.startswith('user/repos?'):
        return [dict(full_name='msapgroup/repo'+str(i)) for i in (range(100) if route.endswith('page=1') else [100])]
    if 'repo1/' in route:raise ValueError('HTTP 403')
    if 'repo2/' in route and route.endswith('page=1'):return dict(artifacts=[{'expired':True}]*100)
    return dict(artifacts=[])
 s.api=Mock(side_effect=api)
 print(s.run(v,'discover'))
 v=s.read(s.CFG);assert len(v['repos'])==101
 print(s.run(v,'discover'))
 report={};res=s.run(v,'sync',report=report.__setitem__);print(res)
 assert len(report)==101 and '403' in report['msapgroup/repo1'] and report['msapgroup/repo100']=='No new builds'
 assert '1 with errors' in res
 assert any('repo2/actions/artifacts?per_page=100&page=2' in c.args[0] for c in s.api.call_args_list)
