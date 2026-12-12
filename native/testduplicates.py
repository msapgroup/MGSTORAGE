import storage as s,io,zipfile,tempfile,hashlib
from pathlib import Path
def zipdata(text):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:z.writestr('x.txt',text)
 return b.getvalue()
with tempfile.TemporaryDirectory() as d:
 s.HOME=Path(d);p=s.HOME/'drive';p.mkdir()
 v=dict(repos=['example/myapp'],drive='disk')
 data={12:zipdata('first')};calls=[];broken=False
 def api(route,t,download=False):
    if download:
        i=int(route.split('/')[-2]);calls.append(i)
        return io.BytesIO(b'bad' if broken else data[i])
    if 'runs/' in route:return dict(conclusion='success')
    return dict(artifacts=[dict(id=i,expired=False,name='build',digest='sha256:'+hashlib.sha256(b).hexdigest(),size_in_bytes=len(b),workflow_run=dict(id=i)) for i,b in data.items()])
 s.api=api
 def sync():
    msg=s.sync_all(v,p,'sample',None);print(msg);return msg
 sync();f=next(p.glob('*.zip'))
 data[13]=data[12];assert '2 duplicates' in sync() and calls==[12]
 data[14]=zipdata('new');sync();assert calls==[12,14]
 f.write_bytes(b'corrupt');broken=True;sync();assert f.read_bytes()==b'corrupt'
 broken=False;assert '1 repaired' in sync() and f.read_bytes()==data[12]
 f.unlink();sync();assert f.read_bytes()==data[12]
 f.rename(p/'my-file.zip');calls.clear();sync();assert not calls
 assert len(list(p.glob('*.zip')))==2 and not list(p.glob('*.part'))
