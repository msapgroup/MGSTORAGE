"""Installer checks. Never execute code from the previous installation."""
from pathlib import Path
import hashlib,json,time,sys

def active_images():
    import ctypes as c
    k=c.WinDLL('kernel32',use_last_error=True)
    u,p=c.c_uint32,c.c_void_p
    k.OpenProcess.restype=p
    count=1024
    while True:
        ids=(u*count)()
        used=u()
        if not k.K32EnumProcesses(ids,c.sizeof(ids),c.byref(used)):raise c.WinError(c.get_last_error())
        if used.value<c.sizeof(ids):break
        count*=2
    result=set()
    buf=c.create_unicode_buffer(32768)
    for pid in ids[:used.value//4]:
        handle=k.OpenProcess(0x1000,False,pid)
        if not handle:continue
        try:
            size=u(len(buf))
            if k.QueryFullProcessImageNameW(p(handle),0,buf,c.byref(size)):
                result.add(Path(buf.value))
        finally:k.CloseHandle(p(handle))
    return result

def wait_idle(bundle,timeout=30,probe=None):
    # Windows refuses write access to a running executable image. Probe only
    # the three private executable paths. Never truncate or write their data.
    files=[bundle/'MGStorage.exe',bundle/'runtime'/'pythonw.exe',bundle/'runtime'/'python.exe']
    end=time.monotonic()+timeout
    while True:
        try:
            if sys.platform=='win32' and not probe and active_images().intersection(files):
                raise BlockingIOError('MG Storage is still running')
            for path in files:
                if path.exists():
                    if probe:probe(path)
                    else:
                        with path.open('r+b'):pass
            return True
        except OSError:
            if time.monotonic()>=end:return False
            time.sleep(.25)

def fingerprint(home):
    path=home/'admin.json'
    try:raw=path.read_bytes()
    except FileNotFoundError:
        if (home/'ready').exists():raise ValueError('Missing account')
        return 'new'
    record=json.loads(raw)
    if not isinstance(record,dict) or not record.get('salt') or not record.get('hash') or 'deadline' not in record:
        raise ValueError('Invalid account')
    return hashlib.sha256(raw).hexdigest()

def check(base,mode):
    home=base.parent/'ServiceData'
    marker=base/'upgrade.check'
    try:
        if mode=='prepare':
            if not wait_idle(base.parent/'bundle'):return 23
            marker.write_text(fingerprint(home),encoding='ascii')
        elif mode=='verify':
            if marker.read_text('ascii')!=fingerprint(home):return 24
            marker.unlink()
        else:return 1
    except (OSError,ValueError):return 24
    return 0

if __name__=='__main__':sys.exit(check(Path(__file__).resolve().parent,sys.argv[1]))
