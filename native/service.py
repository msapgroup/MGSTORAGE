import ctypes as c,sys,os,time,threading,logging,logging.handlers
from pathlib import Path
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
import storage as s
stop=threading.Event()
def record(msg):
    logging.info(msg)
    s.write(s.HOME/'service.json',dict(status=msg,when=time.time(),next=nextsync if nextsync!=float('inf') else 0))
nextsync=0
def worker():
    global nextsync
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',handlers=[logging.handlers.RotatingFileHandler(s.HOME/'service.log',maxBytes=512000,backupCount=3,encoding='utf8')])
    record('Service started')
    signature=None;clean=retry=0;last='';lastStamp=0
    while not stop.is_set():
        try:
            now=time.time()
            if not s.CFG.exists() or not (s.HOME/'ready').exists():msg='Waiting for first desktop setup'
            else:
                v=s.settings(s.read(s.CFG))
                key=(s.CFG.stat().st_mtime_ns,s.TOKEN.exists(),s.disconnected())
                if key!=signature:
                    signature=key;nextsync=s.due(v,now,True);retry=0
                volumes=s.drives()
                if v['drive'] not in volumes:msg='Waiting for selected build drive'
                else:
                    msg='Ready'
                    if not s.TOKEN.exists() or not v['repos']:msg='Waiting for GitHub connection'
                    elif s.disconnected():msg='GitHub disconnected'
                    elif not s.schedule(v):msg='Automatic sync off'
                    elif now>=nextsync and now>=retry:
                        with s.exclusive():
                            if key[0]!=s.CFG.stat().st_mtime_ns:continue
                            if s.disconnected():continue
                            record('Syncing repositories')
                            result=s.supervised(v,lambda name,m:record(name+' - '+m),stop)
                            nextsync=s.due(v,time.time())
                            record(result);last=result;lastStamp=now;msg=result
                    if not stop.is_set() and now>=clean and s.cleanup_enabled(v):
                        with s.exclusive():
                            if key[0]==s.CFG.stat().st_mtime_ns:
                                logging.info(s.run(v,'cleanup'));clean=now+3600
                    plan=s.HOME/'daily.json'
                    if not stop.is_set() and plan.exists() and v['backup'] in volumes:
                        daily=s.read(plan)
                        today=time.strftime('%Y-%m-%d')
                        if daily.get('enabled') and daily.get('date')!=today and time.strftime('%H:%M')>='02:00' and now>=daily.get('retry',0):
                            with s.exclusive():
                                if s.read(plan)!=daily or key[0]!=s.CFG.stat().st_mtime_ns:continue
                                daily['retry']=now+1800;s.write(plan,daily)
                                record('Backing up builds')
                                logging.info(s.run(v,'backup'));daily.update(date=today,retry=0);s.write(plan,daily)
                                msg='Backup completed'
            if msg!=last or now-lastStamp>300:record(msg);last=msg;lastStamp=now
        except BlockingIOError:
            if last!='Desktop operation in progress':last='Desktop operation in progress';record(last)
        except Exception as exc:
            retry=time.time()+60
            msg='Retry pending - '+type(exc).__name__+' (check drive permissions or GitHub connection)'
            if last!=msg:record(msg);last=msg
            stop.wait(50)
        stop.wait(10)
    record('Service stopped')
def dispatch():
    adv=c.WinDLL('advapi32',use_last_error=True)
    U=c.c_uint32;P=c.c_void_p;W=c.c_wchar_p
    Main=c.WINFUNCTYPE(None,U,c.POINTER(W));Handler=c.WINFUNCTYPE(U,U,U,P,P)
    class Entry(c.Structure):_fields_=[('name',W),('main',Main)]
    reg=adv.RegisterServiceCtrlHandlerExW;reg.argtypes=[W,Handler,P];reg.restype=P
    status=adv.SetServiceStatus;status.argtypes=[P,c.POINTER(U)]
    handle=None
    def state(code,step=0,err=0):
        status(handle,(U*7)(16,code,5 if code==4 else 0,err,0,step,15000 if step else 0))
    @Handler
    def handler(control,event,data,ctx):
        if control in (1,5):stop.set();state(3,1)
        return 0 if control in (1,3,5) else 120
    @Main
    def main(argc,argv):
        nonlocal handle
        handle=reg('MGStorage',handler,None)
        if not handle:return
        state(2,1)
        thread=threading.Thread(target=worker,daemon=True);thread.start()
        state(4)
        while not stop.wait(1):
            if not thread.is_alive():os._exit(1)
        step=2
        while thread.is_alive():
            state(3,step);step+=1;thread.join(2)
        state(1)
    table=(Entry*2)();table[0].name='MGStorage';table[0].main=main
    if not adv.StartServiceCtrlDispatcherW(table):raise c.WinError(c.get_last_error())
if __name__=='__main__':dispatch()
