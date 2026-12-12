import service as svc,storage as s,tempfile,os
from pathlib import Path
from unittest.mock import Mock
import logging
class Clock:
 def __init__(self):self.i=0
 def is_set(self):return self.i>=4
 def wait(self,t):self.i+=1
def case(timing,connected=True,manual=False):
 with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);s.HOME=root;s.CFG=root/'settings.json';s.TOKEN=root/'github.bin';s.TOKEN.touch();(root/'ready').touch()
    d='\\\\?\\Volume{12345678-1234-1234-1234-123456789012}\\';b=d.replace('12}', '13}')
    s.store(dict(drive=d,backup=b,days=30,repos=['msapgroup/test'],sync_schedule=timing))
    svc.stop=Clock();s.drives=lambda:{d:'D',b:'E'} if connected and svc.stop.i else {}
    s.write(root/'daily.json',dict(enabled=True));s.run=Mock(return_value='ok')
    svc.worker()
    modes=[call.args[1] for call in s.run.call_args_list]
    print(timing,connected,modes)
    assert ('sync' in modes)==(connected and not manual)
    assert ('cleanup' in modes)==connected
    assert modes.count('sync')<=1
    assert s.read(root/'service.json')['status']=='Service stopped'
    logging.shutdown();logging.getLogger().handlers.clear()
case(15);case(0,True,True);case(60,False)
