import storage as s,tempfile,sys,time,threading
from pathlib import Path
from unittest.mock import Mock
with tempfile.TemporaryDirectory() as tmp:
 s.HOME=Path(tmp);p=s.HOME/'MGStorage';p.mkdir();f=p/'existing.zip';f.write_bytes(b'keep')
 cmd=[sys.executable,'-u','-c',"""import sys,json,time
from pathlib import Path
v=json.loads(input())
file=Path(v['drive'])/'MGStorage'/('.mg-transfer-'+sys.argv[1]+'.part')
file.write_bytes(b'incomplete')
print(json.dumps(['progress','repo','started']))
if v['stall']:time.sleep(60)
print(json.dumps(['done','completed']))"""]
 for action in ['manual','service','normal']:
    start=threading.Event();closing=threading.Event();results=[]
    def work():
        results.append(s.supervised(dict(drive=tmp,stall=action!='normal'),lambda *a:start.set(),closing,cmd))
    t=threading.Thread(target=work);t.start();assert start.wait(4)
    now=time.monotonic()
    if action=='manual':closing.set()
    if action=='service':s.cancel_current()
    t.join(2);assert not t.is_alive() and results
    assert (results[0]=='completed')==(action=='normal')
    assert f.read_bytes()==b'keep' and not list(p.glob('*.part'))
    print(action,results,round(time.monotonic()-now,3))
 s.SERVICE=True
 a=s.App.__new__(s.App);a.closing=threading.Event();a.pending={'sync':1,'discover':2};a.w=Mock();a.logged=True;a.busy=True
 old=s.generation();a.stop();a.stop()
 assert old!=s.generation() and not a.pending and a.closing.is_set()
 a.w.destroy.assert_called_once()
