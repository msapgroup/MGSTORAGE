import io,tempfile,os,zipfile,hashlib,time
from pathlib import Path
import storage as s
with tempfile.TemporaryDirectory() as temp:
    startdir=os.getcwd();os.chdir(temp)
    s.HOME=Path(temp);s.CFG=s.HOME/'settings.json';s.TOKEN=s.HOME/'github.bin'
    g=lambda i:chr(92)*2+'?'+chr(92)+'Volume{12345678-1234-1234-1234-12345678901'+str(i)+'}'+chr(92)
    v=dict(drive=g(1),backup=g(2),days=1,repos=['example/test'])
    for i in range(10):s.store(v)
    assert len(list(s.HOME.glob('settings-*.json')))==7
    try:s.settings(dict(v,backup=g(1)));assert False
    except ValueError:pass
    s.drives=lambda:{}
    try:s.root(g(1));assert False
    except ValueError:pass
    s.drives=lambda:{g(1):'F:',g(2):'G:'}
    for i in (1,2):Path(g(i)).mkdir(exist_ok=True)
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w') as z:z.writestr('sample.txt','build')
    raw=stream.getvalue();digest='sha256:'+hashlib.sha256(raw).hexdigest()
    s.protect=lambda b,x:b
    def mock(route,t,download=False):
        if download:return io.BytesIO(raw)
        if 'runs/' in route:return dict(conclusion='success')
        return dict(artifacts=[dict(expired=False,id=48,name='my build',workflow_run=dict(id=9),size_in_bytes=len(raw),digest=digest)])
    s.api=mock;s.run(v,'link','sample')
    assert s.run(v,'sync').startswith('1')
    assert s.run(v,'sync').startswith('0')
    f=s.builds(s.root(g(1)))[0]
    try:s.receive(io.BytesIO(raw),f.parent/'bad.zip','sha256:'+'a'*64);assert False
    except ValueError:pass
    assert not (f.parent/'bad.zip').exists()
    s.run(v,'backup');assert (s.root(g(2))/'Backup'/f.name).read_bytes()==raw
    assert s.read(s.root(g(2))/'Backup'/'settings.json')==v
    a=s.account('mgstorage',True);assert not s.expired(a)
    old=time.time;now=old();s.time.time=lambda:now+172801
    assert s.expired(a)
    flag=s.HOME/'keep-48';flag.touch();s.run(v,'cleanup');assert f.exists()
    flag.unlink();s.run(v,'cleanup');assert not f.exists()
    assert s.run(v,'sync').startswith('0')
    s.time.time=old;os.chdir(startdir)
    print('Storage, sync, verification, retention, credential deadline and backup tests passed')
