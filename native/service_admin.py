import ctypes,subprocess,sys,time,os,winreg
from pathlib import Path
BASE=Path(__file__).resolve().parent
HOME=BASE.parent/'ServiceData'
SC=str(Path(os.environ['SystemRoot'])/'System32'/'sc.exe')
NAME='MGStorage'
def command(*args,allow=()):
    proc=subprocess.run([SC,*args],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode and proc.returncode not in allow:raise RuntimeError(' '.join(args[:2])+' failed with Windows code '+str(proc.returncode))
    return proc.returncode
def query():
    adv=ctypes.windll.advapi32;ptr=ctypes.c_void_p
    adv.OpenSCManagerW.restype=adv.OpenServiceW.restype=ptr
    mgr=adv.OpenSCManagerW(None,None,1)
    if not mgr:return 0
    h=adv.OpenServiceW(ptr(mgr),NAME,4);adv.CloseServiceHandle(ptr(mgr))
    if not h:return 0
    state=(ctypes.c_uint32*7)()
    ok=adv.QueryServiceStatus(ptr(h),state);adv.CloseServiceHandle(ptr(h))
    return state[1] if ok else 0
def wait(n):
    for _ in range(150):
        if query()==n:return
        time.sleep(1)
    raise RuntimeError('Service did not reach the requested state. Check Windows Event Viewer.')
def manage(mode):
    if mode in ('stop','restart','remove') and query() not in (0,1):
        command('stop',NAME,allow=(1062,1061));wait(1)
    if mode=='remove' and query():command('delete',NAME)
    if mode in ('auto','manual'):command('config',NAME,'start=','delayed-auto' if mode=='auto' else 'demand')
    if mode in ('start','restart'):
        command('start',NAME,allow=(1056,));wait(4)
def install():
    from subprocess import list2cmdline
    cmd=list2cmdline([str(BASE/'runtime'/'python.exe'),'-I','-B',str(BASE/'service.py')])
    op='config' if query() else 'create'
    startup='delayed-auto'
    if op=='config':
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Services\MGStorage') as key:
            start=winreg.QueryValueEx(key,'Start')[0]
            if start==3:startup='demand'
            elif start==4:startup='disabled'
    command(op,NAME,'binPath=',cmd,'start=','auto','obj=',r'NT AUTHORITY\LocalService','DisplayName=','MG Storage')
    command('sidtype',NAME,'unrestricted')
    command('description',NAME,'Scheduled GitHub downloads, backup and retention for MG Storage.')
    command('failure',NAME,'reset=','86400','actions=','restart/60000/restart/120000/restart/300000')
    command('config',NAME,'start=',startup)
    HOME.mkdir(exist_ok=True)
    if HOME.is_junction() or HOME.is_symlink():raise ValueError('Unexpected data directory link')
    import csv
    sid=next(csv.reader([subprocess.check_output([str(Path(SC).with_name('whoami.exe')),'/user','/fo','csv','/nh'],creationflags=subprocess.CREATE_NO_WINDOW).decode('ascii','replace').strip()]))[1]
    acl=str(Path(SC).with_name('icacls.exe'))
    subprocess.run([acl,str(HOME),'/inheritance:r','/grant:r','*S-1-5-18:(OI)(CI)F','*S-1-5-32-544:(OI)(CI)F','*'+sid+':(OI)(CI)M',r'NT SERVICE\MGStorage:(OI)(CI)M'],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if startup!='disabled':manage('start')
if __name__=='__main__':
    try:
        action=sys.argv[1]
        if action=='running':sys.exit(int(query() not in (0,1)))
        if action=='install':install()
        else:manage(action)
    except Exception as e:
        ctypes.windll.user32.MessageBoxW(None,str(e),'MG Storage service',16);sys.exit(1)
