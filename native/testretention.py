import tempfile,os,time
from pathlib import Path
from unittest.mock import patch
import storage as s
with tempfile.TemporaryDirectory() as temp:
    s.HOME=Path(temp)
    p=s.HOME/'build';p.mkdir()
    g=lambda i:'\\\\?\\Volume{12345678-1234-1234-1234-12345678901'+str(i)+'}\\'
    v=dict(drive=g(1),backup='',days=7,repos=[],archive_mode='drive',archive_target=g(2))
    a=s.HOME/'archive';a.mkdir()
    s.root=lambda x:a if x==g(2) else p
    n=dict(v,archive_mode='network',archive_target=r'\\NAS\backup\folder')
    assert s.share_root(s.settings(n)['archive_target'])==r'\\NAS\backup'
    for x in [dict(v,archive_target=g(1)),dict(n,archive_target=r'\\NAS\backup\..\bad'),dict(n,archive_target='Z:\\')]:
        try:s.settings(x);assert False
        except ValueError:pass
    def make(i,days=10):
        f=p/f'MG-build-{i}.zip';f.write_bytes(b'abc')
        t=time.time()-86400*days;os.utime(f,(t,t))
        s.write(s.HOME/f'file-{i}.json',dict(name=f.name,created=t,drive=v['drive'],digest=s.hash_archive(f)[0]))
        return f
    f=make(1);recent=make(2,1);pin=make(3);(s.HOME/'keep-3').touch()
    other=p/'MG-abc-4.zip';other.touch()
    s.retention(dict(v,days=0),p);assert f.exists()
    with patch.object(s,'archive_folder',side_effect=OSError):s.retention(n,p);assert f.exists()
    with patch.object(s.shutil,'copyfileobj',side_effect=OSError):s.retention(v,p);assert f.exists() and not list((a/'Archive').iterdir())
    dest=a/'Archive'/f.name;dest.write_bytes(b'bad')
    s.retention(v,p);assert f.exists() and dest.read_bytes()==b'bad'
    dest.unlink();s.retention(v,p);assert not f.exists() and dest.read_bytes()==b'abc'
    f=make(1);s.retention(v,p);assert not f.exists()
    f=make(5)
    with patch.object(s,'archive_folder',return_value=a):s.retention(n,p);assert not f.exists() and (a/f.name).read_bytes()==b'abc'
    f=make(6);s.retention(dict(v,archive_mode='none'),p);assert not f.exists()
    assert all(x.exists() for x in [recent,pin,other])
    print('Retention checks passed')
