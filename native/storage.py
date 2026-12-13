import os,sys,time,ctypes as C,hashlib,secrets,shutil,subprocess,json,re,threading,queue,zipfile,hmac
from pathlib import Path
from urllib import request,error,parse
from tkinter import Checkbutton,BooleanVar,Tk,Frame,Label,Button,Entry,Listbox,END,StringVar,ttk,messagebox,filedialog
LEGACY=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'MGStorage'
BASE=Path(__file__).resolve().parent
SERVICE=os.name=='nt' and (BASE/'service.py').is_file()
HOME=BASE.parent/'ServiceData' if SERVICE else LEGACY
CFG=HOME/'settings.json'
AUTH=HOME/'admin.json'
TOKEN=HOME/'github.bin'
OUT=queue.Queue()
DARK='#0c1219'; CARD='#17222d'; FG='#edf5ff'; MUTED='#afbfce'; GREEN='#4dcfff'
def atomic(p,b):
    tmp=p.with_name(p.name+'.'+secrets.token_hex(6))
    with tmp.open('xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def write(p,v):atomic(p,json.dumps(v,indent=2).encode())
def read(p):return json.loads(p.read_text('utf8'))
def password(p,s):return hashlib.pbkdf2_hmac('sha256',p.encode(),s.encode(),600000).hex()
def account(p,first=False):
    salt=secrets.token_hex(20)
    return dict(salt=salt,hash=password(p,salt),deadline=time.time()+172800 if first else 0)
def expired(a):return bool(a['deadline'] and time.time()>=a['deadline'])
def protect(b,encrypt,*,user_only=False):
    class Blob(C.Structure):_fields_=[('n',C.c_uint32),('p',C.c_void_p)]
    buf=C.create_string_buffer(b);src=Blob(len(b),C.addressof(buf));dst=Blob()
    crypt=C.windll.crypt32
    fn=crypt.CryptProtectData if encrypt else crypt.CryptUnprotectData
    if not fn(C.byref(src),None,None,None,None,5 if SERVICE and encrypt and not user_only else 1,C.byref(dst)):raise OSError('Windows credential protection failed')
    try:return C.string_at(dst.p,dst.n)
    finally:C.windll.kernel32.LocalFree(C.c_void_p(dst.p))
def login_file():
    return LEGACY/'console-login.bin'

def forget_login():
    login_file().unlink(missing_ok=True)

def remember_login(secret,record):
    payload=json.dumps([record['salt'],secret]).encode()
    data=protect(payload,True,user_only=True)
    LEGACY.mkdir(parents=True,exist_ok=True)
    atomic(login_file(),data)

def saved_login(record):
    try:
        data=login_file().read_bytes()
        salt,secret=json.loads(protect(data,False,user_only=True))
        if not expired(record) and salt==record['salt'] and isinstance(secret,str):
            return secret
    except FileNotFoundError:return ''
    except (OSError,ValueError,TypeError):pass
    try:forget_login()
    except OSError:pass
    return ''

import contextlib
@contextlib.contextmanager
def exclusive(wait=False,closing=None):
    if not SERVICE:
        yield;return
    import msvcrt
    with (HOME/'operation.lock').open('a+b') as f:
        for i in range(601):
            if closing is not None and closing.is_set():raise InterruptedError('Window closed')
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);break
            except OSError:
                if not wait or i==600:raise BlockingIOError('Service busy. Try again after the transfer finishes.')
                if not i:OUT.put(('progress',('Service','Waiting for current job')))
                if closing is None:time.sleep(1)
                else:closing.wait(1)
        yield
def migrate():
    if (HOME/'ready').exists():return
    with exclusive():
        if (HOME/'ready').exists():return
        if (LEGACY/'settings.json').exists() and not CFG.exists():write(CFG,settings(read(LEGACY/'settings.json')))
        if LEGACY.exists():
            for f in LEGACY.iterdir():
                if re.fullmatch(r'admin\.json|last-sync\.json|file-[0-9]+\.json|(?:removed|keep)-[0-9]+|settings-[0-9]+\.json',f.name) and not (HOME/f.name).exists():
                    atomic(HOME/f.name,safe(f).read_bytes())
        if not TOKEN.exists() and can_recover():
            try:atomic(TOKEN,protect(protect((LEGACY/'github.bin').read_bytes(),False),True))
            except OSError:messagebox.showwarning('MG Storage','Reconnect GitHub once on the GitHub tab. Your previous token could not be migrated.')
def control(action):
    args=subprocess.list2cmdline(['-I','-B',str(BASE/'service_admin.py'),action])
    fn=C.windll.shell32.ShellExecuteW;fn.restype=C.c_ssize_t
    if fn(None,'runas',sys.executable,args,str(BASE),1)<=32:raise ValueError('Windows did not approve the service change.')
def service_info():
    import winreg,importlib.util
    spec=importlib.util.spec_from_file_location('service_admin',BASE/'service_admin.py')
    admin=importlib.util.module_from_spec(spec);spec.loader.exec_module(admin)
    code=admin.query()
    label={0:'Unavailable',1:'Stopped',2:'Starting',3:'Stopping',4:'Running'}.get(code,'Paused')
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Services\MGStorage') as key:
            label+=' · '+{2:'Automatic',3:'Manual',4:'Disabled'}.get(winreg.QueryValueEx(key,'Start')[0],'')
    except OSError:pass
    data={}
    if code==4:
        try:data=read(HOME/'service.json')
        except (OSError,ValueError):pass
    return 'Windows service · '+label+'   '+data.get('status',''),data.get('next',0)
def drives():
    k=C.windll.kernel32;res={}
    for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
        path=letter+':'+os.sep
        if letter+':'==os.environ['SystemDrive'].upper() or k.GetDriveTypeW(path) not in (2,3):continue
        guid=C.create_unicode_buffer(128);label=C.create_unicode_buffer(261)
        if not k.GetVolumeNameForVolumeMountPointW(path,guid,128):continue
        if not k.GetVolumeInformationW(path,label,261,None,None,None,None,0):continue
        try:space=shutil.disk_usage(path)
        except OSError:continue
        res[guid.value]=f'{letter}:   {label.value or "Unnamed"}    {space.free/1e9:.1f} GB free of {space.total/1e9:.1f} GB'
    return res
def safe(p):
    if p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction()):raise ValueError('Linked folders are unsupported')
    return p
def root(guid):
    if not guid or guid not in drives():raise ValueError('Selected drive offline. Transfers paused.')
    p=safe(Path(guid)/'MGStorage');p.mkdir(exist_ok=True)
    return p
from datetime import datetime,timedelta
def schedule(v):
    x=v.get('sync_schedule',15)
    if type(x) is int and 0<=x<=1440:return x
    if isinstance(x,str) and re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',x):return x
    raise ValueError('Choose 1-1440 minutes, manual only, or a daily time in 24-hour HH:MM format.')
def due(v,now,initial=False):
    x=schedule(v)
    if x==0:return float('inf')
    if isinstance(x,int):return now if initial else now+60*x
    h,m=map(int,x.split(':'))
    t=datetime.fromtimestamp(now).replace(hour=h,minute=m,second=0,microsecond=0,fold=0)
    if initial and t.timestamp()<=now<t.timestamp()+60:return now
    if t.timestamp()<=now:t+=timedelta(days=1)
    return t.timestamp()
def describe(v):
    x=schedule(v)
    if not x:return 'Manual only'
    if isinstance(x,str):return 'Daily at '+x+' local time'
    return 'Every '+str(x)+(' minute' if x==1 else ' minutes')
AGES=[1,3,7,14,30,60,90,180,365]
def archive_settings(v):
    mode=v.get('archive_mode','none')
    target=v.get('archive_target','')
    if mode not in ('none','drive','network'):raise ValueError('Invalid archive option')
    if mode=='none':return dict(archive_mode=mode,archive_target='')
    if mode=='drive':
        if not re.fullmatch(r'\\\\\?\\Volume\{[0-9A-Fa-f-]{36}\}\\',target) or target.casefold()==v['drive'].casefold():raise ValueError('Choose a different archive volume.')
    else:
        target=target.strip().rstrip('\\')
        parts=target[2:].split('\\')
        if not target.startswith('\\\\') or len(parts)<2 or not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9_.-]*',parts[0]) or any(not x or x.endswith((' ','.')) or any(c in x for c in ':*?"<>|/\0\r\n') for x in parts):
            raise ValueError(r'Enter an existing network folder such as \\NAS\Backups.')
    return dict(archive_mode=mode,archive_target=target)
def retention_text(v):
    if not cleanup_enabled(v):return 'Keep all' + (' · offload on manual deletion' if v.get('archive_mode','none')!='none' else '')
    label={'none':'Delete','drive':'Archive to drive','network':'Archive to network'}[v.get('archive_mode','none')]
    rules=[]
    if v['days']:rules.append('after '+str(v['days'])+(' day' if v['days']==1 else ' days'))
    if v.get('latest'):rules.append('beyond latest '+str(v['latest'])+' per repository')
    return label+' '+' or '.join(rules)
def share_root(target):return '\\\\'+'\\'.join(target[2:].split('\\')[:2])
def connect_share(target):
    key=HOME/'archive-login.bin'
    if not key.exists():return
    info=json.loads(protect(key.read_bytes(),False))
    if info['path'].casefold()!=target.casefold():return
    class Resource(C.Structure):
        _fields_=[(name,C.c_uint32) for name in ('scope','type','display','usage')]+[(name,C.c_wchar_p) for name in ('local','remote','comment','provider')]
    res=Resource();res.type=1;res.remote=share_root(target)
    rc=C.windll.mpr.WNetAddConnection2W(C.byref(res),info['password'],info['username'],0)
    if rc:raise ValueError('Network login failed (Windows '+str(rc)+'). Check share permissions and credentials.')
def archive_folder(v):
    opts=archive_settings(v);target=opts['archive_target']
    if opts['archive_mode']=='drive':folder=root(target)
    elif opts['archive_mode']=='network':
        connect_share(target)
        base=safe(Path(target))
        if not base.is_dir():raise ValueError('Network folder unavailable')
        folder=safe(base/'MGStorage');folder.mkdir(exist_ok=True)
    else:raise ValueError('Select an archive destination first')
    q=safe(folder/'Archive');q.mkdir(exist_ok=True)
    return q
def verified_copy(src,q,digest,stamp):
    dest=safe(q/src.name)
    if not dest.exists():
        tmp=q/('.mg-archive-'+secrets.token_hex(16)+'.part')
        try:
            with src.open('rb') as inp,tmp.open('xb') as out:
                shutil.copyfileobj(inp,out,1024*1024);out.flush();os.fsync(out.fileno())
            if hash_archive(tmp)[0]!=digest:raise ValueError('Archive checksum mismatch')
            if dest.exists():raise ValueError('Archive file appeared during copy')
            tmp.rename(dest)
        finally:tmp.unlink(missing_ok=True)
    if dest.samefile(src) or hash_archive(dest)[0]!=digest or fingerprint(src)!=stamp:
        raise ValueError('Archive conflict or checksum mismatch')
LIMITS=[1,3,5,10]
def cleanup_enabled(v):return bool(v['days'] or v.get('latest'))
def size_text(n):
    for unit in ('B','KB','MB','GB','TB'):
        if n<1000 or unit=='TB':return (str(n) if unit=='B' else f'{n:.1f}')+' '+unit
        n/=1000

def inventory(v,p):
    rows=[];now=time.time();counts={}
    for f in builds(p):
        ident=f.stem.rsplit('-',1)[1]
        meta=HOME/('file-'+ident+'.json')
        try:
            stamp=fingerprint(f)
            try:m=read(safe(meta))
            except (ValueError,OSError):m={}
            managed=isinstance(m,dict) and m.get('drive')==v['drive'] and m.get('name')==f.name and isinstance(m.get('created'),(float,int))
            if not managed:m={}
            repo=m.get('repo','')
            if not repo:
                matches=[r for r in v['repos'] if f.name.lower().startswith('mg-'+r.replace('/','-').lower()+'-')]
                if len(matches)==1:repo=matches[0]
            date=m.get('created',stamp[1]/1e9)
            due=max(date,stamp[1]/1e9)+v['days']*86400-now
            pinned=(HOME/('keep-'+ident)).exists()
            eligible=managed and not pinned
            expired=eligible and bool(v['days']) and due<=0
            status='Untracked' if not managed else 'Protected' if pinned else 'Expired' if expired else ('Expires in '+str(int((due+86399)//86400) or 1)+'d') if v['days'] else 'Keep'
            rows.append(dict(file=f,ident=ident,meta=m,stamp=stamp,repo=repo,eligible=eligible,expired=expired,status=status,date=date))
        except FileNotFoundError:continue
    # A first sync can download historical artifacts in reverse order.
    for row in sorted(rows,key=lambda x:int(x['ident']),reverse=True):
        if not row['eligible'] or not v.get('latest'):continue
        if not row['repo'] or row['meta'].get('aliases'):
            if not row['expired']:row['status']='Age only'
            continue
        key=row['repo'].casefold()
        counts[key]=counts.get(key,0)+1
        if counts[key]>v['latest']:
            row.update(expired=True,status='Over limit')
        elif not row['expired'] and not v['days']:row['status']='Latest'
    return rows

def cleanup_plan(rows,expired_only,selected=None):
    return {r['file'].name:r['stamp'] for r in rows if r['eligible'] and (not expired_only or r['expired']) and (selected is None or r['file'].name in selected)}

def retention(v,p,plan=None,expired_only=True):
    if plan is None and not cleanup_enabled(v):return 'Keep all'
    removed=held=freed=0;reason='';folder=None
    rows=inventory(v,p)
    allowed=cleanup_plan(rows,expired_only or plan is None)
    if plan is None:plan=allowed
    held=sum(allowed.get(name)!=stamp for name,stamp in plan.items())
    for row in rows:
        f=row['file'];ident=row['ident'];m=row['meta'];pin=HOME/('keep-'+ident)
        if f.name not in plan or allowed.get(f.name)!=plan[f.name]:continue
        try:
            digest,stamp=hash_archive(f)
            if stamp!=row['stamp']:raise ValueError('Build changed since preview')
            if m.get('digest') and m['digest'].lower()!=digest:raise ValueError('Local file changed')
            if v.get('archive_mode','none')!='none':
                if folder is None:folder=archive_folder(v)
                verified_copy(f,folder,digest,stamp)
            if pin.exists() or fingerprint(f)!=stamp:raise ValueError('File changed during cleanup')
            markers=[]
            try:
                for key in [ident]+m.get('aliases',[]):
                    if key.isdecimal():
                        marker=HOME/('removed-'+key)
                        if not marker.exists():
                            marker.touch(exist_ok=False);markers.append(marker)
                if pin.exists() or fingerprint(f)!=stamp:raise ValueError('File changed during cleanup')
                f.unlink()
            except Exception:
                for marker in markers:marker.unlink(missing_ok=True)
                raise
            removed+=1;freed+=stamp[0]
        except (OSError,ValueError,KeyError) as exc:
            held+=1;reason=str(exc) if isinstance(exc,ValueError) else type(exc).__name__
            if folder is None and v.get('archive_mode','none')!='none':
                held=len(plan)-removed;break
    result=f'{removed} removed locally · {size_text(freed)} reclaimed · {held} held' + (' · '+reason if reason else '')
    write(HOME/'retention-result.json',dict(summary=result,time=time.strftime('%Y-%m-%d %H:%M'),bytes_freed=freed))
    return result
def settings(v):
    for key in ('drive','backup'):
        if v[key] and not re.fullmatch(r'\\\\\?\\Volume\{[0-9A-Fa-f-]{36}\}\\',v[key]):raise ValueError('Invalid volume')
    if v['backup'] and v['drive']==v['backup']:raise ValueError('Use a different backup volume')
    if type(v.get('latest',0)) is not int or v.get('latest',0) not in [0]+LIMITS:raise ValueError('Invalid build count')
    if v['days'] not in [0]+AGES:raise ValueError('Invalid retention')
    if not isinstance(v['repos'],list):raise ValueError('Invalid repositories')
    for r in v['repos']:
        if not re.fullmatch('[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+',r) or r.endswith(('/.','/..')):raise ValueError('Use owner/repository names')
    return dict({k:v[k] for k in ('drive','backup','days','repos')},latest=v.get("latest",0),sync_schedule=schedule(v),**archive_settings(v))
def store(v):
    v=settings(v)
    if CFG.exists():
        atomic(HOME/('settings-'+str(time.time_ns())+'.json'),CFG.read_bytes())
        for p in sorted(HOME.glob('settings-*.json'))[:-7]:p.unlink()
    write(CFG,v)
class Direct(request.HTTPRedirectHandler):
    def redirect_request(self,*a):return None
import ssl,socket
def tls():
    if os.name=='nt':
        import truststore
        context=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    else:context=ssl.create_default_context()
    context.set_alpn_protocols(['http/1.1'])
    return context
def diagnostic(exc):
    e=getattr(exc,'reason',exc)
    if isinstance(e,socket.gaierror):return 'DNS lookup failed. Check the internet connection and DNS settings.'
    if isinstance(e,ssl.SSLCertVerificationError):return 'Windows certificate validation failed. Check the PC clock and trusted certificates.'
    if isinstance(e,ssl.SSLError):return 'TLS negotiation failed. Check Windows updates and HTTPS proxy settings.'
    if isinstance(e,TimeoutError):return 'Connection timed out. Check internet access and the proxy.'
    if '407' in str(e):return 'Proxy authentication required (407). Check Windows proxy settings.'
    code=getattr(e,'winerror',None) or getattr(e,'errno',None)
    return 'Network connection failed'+(' (code '+str(code)+')' if isinstance(code,int) else '')+'. Check the connection and proxy.'
def api(route,token,download=False):
    host='api.github.com'
    listing=route.startswith('user/repos?')
    address='https://api.github.com/'+(route if listing or route=='user' else ('repos/'+route if route else ''))
    headers={'User-Agent':'MG-Storage-Windows','Accept':'application/vnd.github+json'}
    if token:
        if not re.fullmatch('[a-zA-Z0-9_]+',token):raise ValueError('Paste only the token, without spaces or quotes.')
        headers['Authorization']='Bearer '+token
    opener=request.build_opener(Direct,request.HTTPSHandler(context=tls()))
    try:
        try:
            with opener.open(request.Request(address,headers=headers),timeout=30) as resp:
                data=json.load(resp)
                if not isinstance(data,list if listing else dict):raise ValueError('Unexpected response from GitHub')
                return data
        except error.HTTPError as e:
            if not download or e.code!=302:raise
            url=e.headers.get('Location','')
            parts=parse.urlsplit(url)
            if parts.scheme!='https' or not parts.hostname or parts.username:raise ValueError('Invalid GitHub download location')
            host=parts.hostname
            return opener.open(request.Request(url),timeout=60)
    except error.HTTPError as e:
        msg={401:'Token rejected. Check the token or expiration date.',403:'Access denied. Check Actions read permission or API limits.',404:'Repository or artifact unavailable. Check the name and selected repositories.',407:'Proxy login required.',429:'Rate limit reached. Try later.'}.get(e.code,'Unexpected HTTP response.')
        raise ValueError(host+' HTTP '+str(e.code)+' '+('/'.join(route.split('/')[:2])+' ' if route else '')+msg) from None
    except (error.URLError,OSError) as e:
        raise ValueError(host+' - '+diagnostic(e)) from None
    except json.JSONDecodeError:raise ValueError('Unexpected GitHub response. Check for a network sign-in page.') from None
# Each sync has a separate process. Only its parent can terminate that process.
def token_state():
    try:
        if not protect(safe(TOKEN).read_bytes(),False).decode().strip():return 'unreadable'
        return 'saved'
    except FileNotFoundError:return 'missing'
    except (OSError,ValueError):return 'unreadable'
def can_recover():
    return SERVICE and not (HOME/'github.forgotten').exists() and (LEGACY/'github.bin').is_file()
def recover_token():
    if token_state()=='saved' or not can_recover():raise ValueError('No eligible previous token.')
    try:secret=protect(safe(LEGACY/'github.bin').read_bytes(),False).decode()
    except (ValueError,OSError):raise ValueError('Sign in with the original Windows account or enter a token again.') from None
    login=api('user',secret).get('login')
    if not login:raise ValueError('Previous GitHub account could not be verified.')
    encrypted=protect(secret.encode(),True)
    if protect(encrypted,False)!=secret.encode():raise ValueError('Could not verify protected token.')
    pause_github()
    atomic(TOKEN,encrypted)
    return 'Recovered token for '+login+' · check the account before choosing Reconnect'
def restore_settings(new):
    if TOKEN.exists():pause_github()
    store(dict(new,days=0,latest=0))
def disconnected():
    return (HOME/'github.paused').exists()
def pause_github():
    atomic(HOME/'github.paused',b'paused')
    cancel_current()
def resume_github():
    secret=protect(TOKEN.read_bytes(),False).decode()
    if not api('user',secret).get('login'):raise ValueError('GitHub account could not be verified.')
    (HOME/'github.paused').unlink(missing_ok=True)
    return 'GitHub reconnected · saved token verified'
def generation():
    try:return (HOME/'cancel-sync').read_bytes()
    except FileNotFoundError:return b''
def cancel_current():
    atomic(HOME/'cancel-sync',secrets.token_bytes(16))
def child_sync(nonce):
    global transfer_id
    if not re.fullmatch('[a-f0-9]{32}',nonce):return 1
    transfer_id=nonce
    def emit(*msg):print(json.dumps(msg,ensure_ascii=True),flush=True)
    try:
        v=settings(json.loads(sys.stdin.readline()))
        emit('done',run(v,'sync',report=lambda r,m:emit('progress',r,m)))
    except Exception as exc:
        emit('error',str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
    return 0
transfer_id=None
def supervised(v,report,closing=None,command=None):
    if not SERVICE and command is None:return run(v,'sync',report=report)
    cancelled='Sync cancelled. Completed builds retained.'
    ticket=generation()
    def interrupted():
        return (closing is not None and closing.is_set()) or disconnected() or generation()!=ticket
    if interrupted():return cancelled
    nonce=secrets.token_hex(16)
    cmd=command or [str(BASE/'runtime'/'python.exe'),'-I','-B','-u',str(BASE/'storage.py'),'--sync-worker']
    messages=queue.Queue()
    proc=subprocess.Popen([*cmd,nonce],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),text=True,encoding='ascii')
    def reader():
        try:
            for line in proc.stdout:messages.put(json.loads(line))
        finally:messages.put(None)
    thread=threading.Thread(target=reader,daemon=True);thread.start()
    try:
        proc.stdin.write(json.dumps(v,ensure_ascii=True)+'\n');proc.stdin.close()
        while True:
            if interrupted():return cancelled
            try:item=messages.get(timeout=.1)
            except queue.Empty:continue
            if item is None:raise ValueError('Sync worker stopped unexpectedly. Retry Sync all.')
            if item[0]=='progress':report(item[1],item[2]);continue
            if item[0]=='error':raise ValueError(item[1])
            if item[0]=='done':
                proc.wait(timeout=5)
                return item[1]
    finally:
        if proc.poll() is None:
            proc.terminate();proc.wait(timeout=5)
        thread.join(timeout=1)
        proc.stdout.close()
        if not proc.stdin.closed:proc.stdin.close()
        try:
            folder=Path(v['drive'])/'MGStorage'
            if command is not None or v['drive'] in drives():
                (safe(folder)/('.mg-transfer-'+nonce+'.part')).unlink(missing_ok=True)
        except (OSError,ValueError):pass
def receive(resp,target,digest,replace=False):
    if not re.fullmatch('sha256:[a-fA-F0-9]{64}',digest or ''):raise ValueError('Missing SHA-256 digest')
    tmp=target.parent/('.mg-transfer-'+(transfer_id or secrets.token_hex(16))+'.part');h=hashlib.sha256()
    try:
        with tmp.open('xb') as out:
            while b:=resp.read(1024*1024):h.update(b);out.write(b)
            out.flush();os.fsync(out.fileno())
        if 'sha256:'+h.hexdigest()!=digest.lower() or not zipfile.is_zipfile(tmp):raise ValueError('Archive verification failed')
        if replace:os.replace(tmp,target)
        else:tmp.rename(target)
    finally:tmp.unlink(missing_ok=True)
def builds(p):
    return sorted([safe(f) for f in p.glob('MG-*.zip') if f.is_file() and re.fullmatch(r'MG-[\w.-]+-[0-9]+\.zip',f.name)],key=lambda x:x.stat().st_mtime,reverse=True)
def unique(names):
    out={}
    for name in names:
        if name.strip():out.setdefault(name.strip().lower(),name.strip())
    return list(out.values())
def repo_label(name,repos=()):
    short=name.rsplit('/',1)[-1]
    if sum(r.rsplit('/',1)[-1].casefold()==short.casefold() for r in repos)>1:return name
    return short
def repo_input(v,text,secret):
    entries=unique(text.split(','))
    owner=None
    if any('/' not in item for item in entries):
        owner=api('user',secret).get('login','')
        if not re.fullmatch('[A-Za-z0-9_-]+',owner):raise ValueError('Could not identify the account. Use owner/repository.')
    additions=[item if '/' in item else owner+'/'+item for item in entries]
    return settings(dict(v,repos=unique(v['repos']+additions)))
def discover(v,token=None):
    secret=token or protect(TOKEN.read_bytes(),False).decode()
    names=[];page=1
    while True:
        chunk=api('user/repos?affiliation=owner&sort=full_name&direction=asc&per_page=100&page='+str(page),secret)
        names.extend(x['full_name'] for x in chunk)
        if len(chunk)<100:break
        page+=1
    if not names:raise ValueError('No owned repositories visible. Check token access.')
    new=settings(dict(v,repos=unique(v['repos']+names)))
    if token:atomic(TOKEN,protect(secret.encode(),True))
    store(new)
    return f"Added {len(new['repos'])-len(v['repos'])} repositories. {len(new['repos'])} selected. Click Sync all."
def artifacts(repo,token):
    page=1
    while True:
        data=api(repo+'/actions/artifacts?per_page=100&page='+str(page),token)
        yield from data['artifacts']
        if len(data['artifacts'])<100:break
        page+=1
def fingerprint(f):
    st=f.stat()
    return (st.st_size,st.st_mtime_ns,st.st_ino)
def hash_archive(f):
    stamp=fingerprint(f)
    with safe(f).open('rb') as stream:
        digest='sha256:'+hashlib.file_digest(stream,'sha256').hexdigest()
    if stamp!=fingerprint(f):raise ValueError('Archive changed during verification. Retry sync.')
    return digest,stamp
def selected_config(v,chosen):
    if not chosen:raise ValueError('Select one or more repositories in the table first.')
    if not set(chosen).issubset(v['repos']):raise ValueError('Repository list changed. Select again.')
    return dict(v,repos=[r for r in v['repos'] if r in chosen])

def sync_all(v,p,token,report):
    repos=unique(v['repos'])
    if not repos:raise ValueError('Add repositories first.')
    index={};downloads=duplicates=repairs=avoided=errors=failed=0
    def record(f,digest,stamp):
        index.setdefault(digest,{})[f]=stamp
    for f in p.iterdir():
        if f.suffix.lower()!='.zip' or not f.is_file() or f.is_symlink():continue
        try:record(f,*hash_archive(f))
        except (ValueError,OSError):errors+=1
    def match(digest):
        for f,stamp in list(index.get(digest,{}).items()):
            if f.is_file() and not f.is_symlink() and fingerprint(f)==stamp:return f
            del index[digest][f]
        return None
    def note(exc):
        return str(exc) if isinstance(exc,ValueError) else type(exc).__name__
    for num,r in enumerate(repos,1):
        start,skip,fix,err=downloads,duplicates,repairs,errors
        last=''
        if report:report(r,f'Checking {num}/{len(repos)}')
        try:
            for a in artifacts(r,token):
                if a['expired']:continue
                try:
                    ident=str(int(a['id']))
                    if (HOME/('removed-'+ident)).exists():continue
                    digest=(a.get('digest') or '').lower()
                    if not re.fullmatch('sha256:[a-f0-9]{64}',digest):raise ValueError('Missing SHA-256 digest')
                    name=re.sub('[^A-Za-z0-9_.-]','_',a['name'])[:55]
                    dest=safe(p/('MG-'+r.replace('/','-')[:60]+'-'+name+'-'+ident+'.zip'))
                    meta=HOME/('file-'+ident+'.json')
                    old=read(meta) if meta.exists() else {}
                    own=old.get('drive')==v['drive'] and old.get('name')==dest.name
                    present=dest.exists()
                    correct=present and index.get(digest,{}).get(dest)==fingerprint(dest)
                    repair=present and own and not correct
                    candidate=match(digest)
                    if correct or (candidate and not repair):
                        if not correct and candidate.name.startswith('MG-'):
                            owner=candidate.stem.rsplit('-',1)[-1]
                            if owner.isdecimal():
                                ref=HOME/('file-'+owner+'.json')
                                if ref.exists():
                                    m=read(ref)
                                    if m.get('name')==candidate.name and m.get('drive')==v['drive'] and ident not in m.get('aliases',[]):
                                        m.setdefault('aliases',[]).append(ident);write(ref,m)
                        duplicates+=1;avoided+=(dest if correct else candidate).stat().st_size
                        continue
                    if present and not own:raise ValueError('Conflicting unmanaged ZIP. Rename it before syncing.')
                    rid=int(a['workflow_run']['id'])
                    if api(r+'/actions/runs/'+str(rid),token)['conclusion']!='success':continue
                    if shutil.disk_usage(p).free<int(a['size_in_bytes'])+100000000:raise ValueError('Insufficient free space')
                    if repair and candidate:
                        with candidate.open('rb') as response:receive(response,dest,digest,True)
                        avoided+=dest.stat().st_size
                    else:
                        with api(r+'/actions/artifacts/'+ident+'/zip',token,True) as response:receive(response,dest,digest,repair)
                        downloads+=1
                    if repair:repairs+=1
                    record(dest,digest,fingerprint(dest))
                    write(meta,dict(repo=r,drive=v['drive'],name=dest.name,created=time.time(),digest=digest,aliases=old.get('aliases',[]) if own else []))
                except Exception as exc:
                    errors+=1;last=note(exc)
        except Exception as exc:
            errors+=1;last=note(exc)
        result=f'{downloads-start} downloaded, {duplicates-skip} duplicates, {repairs-fix} repaired' if (downloads,duplicates,repairs)!=(start,skip,fix) else 'No new builds'
        if errors>err:
            failed+=1;result+=f' · {errors-err} errors · '+last
        if report:report(r,result)
    amount=f'{avoided/1e9:.2f} GB' if avoided>=10**9 else f'{avoided/1e6:.2f} MB' if avoided>=10000 else f'{avoided:,} bytes'
    result=f'{downloads} downloaded · {duplicates} duplicates skipped · {repairs} repaired · {amount} transfer avoided · {errors} errors ({len(repos)} repositories, {failed} with errors)'
    if len(repos)==1:result=result.replace('1 repositories','1 repository')+' · '+repos[0]
    write(HOME/'last-sync.json',dict(summary=result,time=time.strftime('%Y-%m-%d %H:%M'),bytes_avoided=avoided))
    return result
def run(v,mode,token=None,report=None):
    if mode=='testarchive':
        q=archive_folder(v);probe=q/('.mg-test-'+secrets.token_hex(12))
        try:
            probe.write_bytes(b'MG Storage')
            if probe.read_bytes()!=b'MG Storage':raise ValueError('Archive read failed')
        finally:probe.unlink(missing_ok=True)
        return 'Archive folder verified for this Windows login. Service checks each copy separately.'
    if mode=='recover':return recover_token()
    if mode=='resume':return resume_github()
    if mode=='sync' and disconnected():return 'GitHub disconnected'
    if mode=='discover':return discover(v,token)
    if mode=='probe':
        result=api('',None)
        if 'current_user_url' not in result:raise ValueError('Unexpected API response. Check your network sign-in page.')
        return 'GitHub network OK. No token used. Now try Test and connect.'
    if mode=='link':
        token=token or protect(TOKEN.read_bytes(),False).decode()
        for r in v['repos']:api(r+'/actions/artifacts?per_page=1',token)
        atomic(TOKEN,protect(token.encode(),True));return 'GitHub connection verified'
    p=root(v['drive'])
    if mode=='backup':
        d=root(v['backup']);q=safe(d/'Backup');q.mkdir(exist_ok=True)
        for f in builds(p):
            dest=safe(q/f.name)
            if not dest.exists():
                tmp=q/(secrets.token_hex(12)+'.part')
                shutil.copy2(f,tmp);tmp.rename(dest)
        write(q/'settings.json',v);return 'Backup completed'
    if mode=='sync':return sync_all(v,p,protect(TOKEN.read_bytes(),False).decode(),report)
    if mode=='cleanup':return retention(v,p)
    if mode=='manualcleanup':
        if settings(read(CFG))!=settings(v):raise ValueError('Settings changed. Refresh Builds and review again.')
        return retention(v,p,v['_plan'],v['_expired'])
# The notification window shares Tk's UI thread. Only queue actions in its
# native callback so Tk never re-enters a widget while dispatching a message.
TRAY_TITLE='MSAPGROUP.MGStorage.Console.1'
TRAY_EVENT=0x8001
TRAY_OPEN=0x8002
def user_function(name,result,*args):
    fn=getattr(C.windll.user32,name)
    fn.restype=result
    fn.argtypes=args
    return fn

def activate_console():
    P,W=C.c_void_p,C.c_wchar_p
    hwnd=user_function('FindWindowW',P,W,W)('STATIC',TRAY_TITLE)
    return bool(hwnd and user_function('PostMessageW',C.c_int,P,C.c_uint,C.c_size_t,C.c_ssize_t)(hwnd,TRAY_OPEN,0,0))

class TrayIconData(C.Structure):
    _fields_=[('size',C.c_uint32),('hwnd',C.c_void_p),('id',C.c_uint32),
              ('flags',C.c_uint32),('message',C.c_uint32),('icon',C.c_void_p),
              ('tip',C.c_wchar*128),('state',C.c_uint32),('mask',C.c_uint32),
              ('info',C.c_wchar*256),('version',C.c_uint32),('title',C.c_wchar*64),
              ('infoFlags',C.c_uint32),('guid',C.c_byte*16),('balloon',C.c_void_p)]

class ConsoleTray:
    def __init__(self,app):
        self.app=app
        self.w=app.w
        self.hidden=False
        self.closed=False
        self.events=queue.SimpleQueue()
        self.data=TrayIconData()
        self.previous=None
        self.last_state='normal'
        self.w.after(150,self.poll)

    def prepare(self):
        if self.previous:return
        P,U,I,W,L=C.c_void_p,C.c_uint,C.c_int,C.c_wchar_p,C.c_ssize_t
        data=self.data
        self.notify=C.windll.shell32.Shell_NotifyIconW
        self.notify.argtypes=[U,C.POINTER(TrayIconData)]
        self.notify.restype=I
        self.taskbar=user_function('RegisterWindowMessageW',U,W)('TaskbarCreated')
        self.setproc=user_function('SetWindowLongPtrW',L,P,I,P)
        self.callproc=user_function('CallWindowProcW',L,P,P,U,C.c_size_t,L)
        self.callback=C.WINFUNCTYPE(L,P,U,C.c_size_t,L)(self.dispatch)
        data.size=C.sizeof(data)
        data.id=1
        data.flags=7
        data.message=TRAY_EVENT
        data.tip='MG Storage · Click to open'
        data.icon=user_function('LoadImageW',P,P,W,U,I,I,U)(None,str(BASE/'mg.ico'),1,32,32,16)
        if not data.icon:raise OSError('Could not load MG icon')
        data.hwnd=user_function('CreateWindowExW',P,U,W,W,U,I,I,I,I,P,P,P,P)(
            0x80,'STATIC',TRAY_TITLE,0x80000000,0,0,0,0,None,None,None,None)
        if not data.hwnd:raise OSError('Could not create tray window')
        self.previous=self.setproc(data.hwnd,-4,C.cast(self.callback,P))
        if not self.previous:raise OSError('Could not register tray callback')

    def dispatch(self,hwnd,msg,wp,lp):
        if msg==TRAY_EVENT:
            if lp in (0x202,0x203):self.events.put('open')
            if lp==0x205:self.events.put('menu')
            return 0
        if msg==TRAY_OPEN or msg==0x10:
            self.events.put('open')
            return 0
        if self.taskbar and msg==self.taskbar:self.events.put('restart')
        return self.callproc(self.previous,hwnd,msg,wp,lp)

    def shell(self,op):
        return self.notify(op,C.byref(self.data))

    def minimize(self):
        if self.hidden or self.closed:return
        if self.shell(0):
            self.hidden=True
            self.w.withdraw()

    def restore(self):
        if self.hidden:
            self.shell(2)
            self.hidden=False
        self.w.deiconify()
        self.w.state(self.last_state)
        self.w.lift()
        self.w.focus_force()

    def menu(self):
        P,U,I,W=C.c_void_p,C.c_uint,C.c_int,C.c_wchar_p
        hwnd=self.data.hwnd
        menu=user_function('CreatePopupMenu',P)()
        if not menu:return self.restore()
        try:
            add=user_function('AppendMenuW',I,P,U,C.c_size_t,W)
            add(menu,0,1,'Open MG Storage')
            add(menu,0,2,'Exit desktop')
            pt=(C.c_int32*2)()
            user_function('GetCursorPos',I,P)(C.byref(pt))
            user_function('SetForegroundWindow',I,P)(hwnd)
            choice=user_function('TrackPopupMenu',I,P,U,I,I,I,P,P)(menu,0x102,pt[0],pt[1],0,hwnd,None)
            user_function('PostMessageW',I,P,U,C.c_size_t,C.c_ssize_t)(hwnd,0,0,0)
        finally:user_function('DestroyMenu',I,P)(menu)
        if choice==1:self.restore()
        if choice==2:self.app.stop()

    def poll(self):
        if self.closed:return
        try:
            self.prepare()
            while not self.events.empty():
                event=self.events.get_nowait()
                if event=='open':self.restore()
                elif event=='restart' and self.hidden:
                    if not self.shell(0) and not self.shell(1):self.restore()
                elif event=='menu' and self.hidden:self.menu()
                if self.closed:return
            state=self.w.state()
            if state in ('normal','zoomed'):self.last_state=state
            if state=='iconic':self.minimize()
        except Exception:
            if self.hidden:self.w.deiconify()
            self.close()
            self.app.status.set('Tray unavailable · using the taskbar')
            return
        self.w.after(120,self.poll)

    def close(self):
        if self.closed:return
        self.closed=True
        if self.hidden:self.shell(2)
        if self.previous:self.setproc(self.data.hwnd,-4,self.previous)
        if self.data.hwnd:user_function('DestroyWindow',C.c_int,C.c_void_p)(self.data.hwnd)
        if self.data.icon:user_function('DestroyIcon',C.c_int,C.c_void_p)(self.data.icon)

class App:
    def __init__(self,w):
        self.w=w;w.iconbitmap(str(Path(sys.argv[0]).parent/'mg.ico'));self.logo=__import__('tkinter').PhotoImage(file=str(Path(sys.argv[0]).parent/'mg.png')).subsample(4);w.title('MG Storage  |  MSAPGROUP LLC');w.geometry('940x740');w.minsize(740,650);w.configure(bg=DARK)
        self.closing=threading.Event();self.serviceInfo=StringVar();self.pending={};self.active=None;self.busy=False;self.logged=False;self.next=0;self.last=0;self.events={};self.timing=StringVar();self.next=due(read(CFG),time.time(),True)
        self.status=StringVar(value='Ready');self.disk=StringVar()
        w.protocol('WM_DELETE_WINDOW',self.stop)
        w.report_callback_exception=lambda cls,e,t:messagebox.showerror('MG Storage',str(e))
        self.login();self.tick()
        self.tray=ConsoleTray(self) if os.name=='nt' else None
    def clear(self):
        for c in self.w.winfo_children():c.destroy()
        self.area=Frame(self.w,bg=DARK);self.area.pack(fill='both',expand=True,padx=28,pady=20)
    def label(self,text,n=11,color=FG):
        x=Label(self.area,text=text,font=('Segoe UI',n),bg=DARK,fg=color,justify='left',wraplength=650)
        x.pack(anchor='w',pady=4);return x
    def button(self,text,fn,parent=None):
        b=Button(parent or self.area,text=text,command=fn,bg=CARD,fg=GREEN,activebackground=GREEN,relief='flat',padx=13,pady=8,font=('Segoe UI',10),cursor='hand2')
        b.pack(side='left' if parent else 'top',anchor='w',pady=5,padx=2)
        return b
    def entry(self,label,value='',hide=False):
        self.label(label,10,MUTED);e=Entry(self.area,show='*' if hide else '',width=65,font=('Segoe UI',12),fg=FG,bg=CARD,insertbackground=FG,relief='flat');e.insert(0,value);e.pack(anchor='w',ipady=6);return e
    def combo(self,label,values,current):
        self.label(label,10,MUTED);x=ttk.Combobox(self.area,state='readonly',values=values,width=72);x.current(current);x.pack(anchor='w',ipady=4);return x
    def login(self):
        self.pending.clear()
        self.logged=False;self.clear();self.label('  MG Storage',26,GREEN).config(image=self.logo,compound='left');self.label('Administrator sign in')
        u=self.entry('Username','admin')
        p=self.entry('Password',saved_login(read(AUTH)),hide=True)
        p.focus_set()
        remember=BooleanVar(value=bool(p.get()))
        def toggle_login():
            if remember.get():return
            try:forget_login()
            except OSError:
                remember.set(True)
                messagebox.showwarning('MG Storage','Could not remove the saved login. Check your Windows profile permissions.')
            p.delete(0,END);p.focus_set()
        Checkbutton(self.area,text='Remember password for this Windows user',variable=remember,command=toggle_login,bg=DARK,fg=FG,activebackground=DARK,activeforeground=GREEN,selectcolor=CARD,font=('Segoe UI',11)).pack(anchor='w',pady=6)
        self.label('Anyone using your unlocked Windows account can sign in with a saved password.',10,MUTED)
        def check():
            a=read(AUTH)
            if u.get()!='admin' or not hmac.compare_digest(password(p.get(),a['salt']),a['hash']):
                p.delete(0,END);return messagebox.showerror('Sign in','Incorrect username or password')
            if remember.get() and not expired(a):
                try:remember_login(p.get(),a)
                except OSError:messagebox.showwarning('MG Storage','Sign-in succeeded, but Windows could not save this password.')
            p.delete(0,END)
            self.logged=True
            if expired(a):self.change()
            else:self.show('Dashboard')
        self.button('Sign in',check);p.bind('<Return>',lambda e:check());self.label('Powered By MSAPGROUP LLC',10,MUTED)
    def change(self):
        self.pending.clear()
        self.clear();self.view='Password';self.label('Change administrator password',21)
        a=self.entry('New password · at least 12 characters',hide=True);b=self.entry('Confirm password',hide=True)
        def save():
            if a.get()!=b.get() or len(a.get().strip())<12:raise ValueError('Use matching passwords of at least 12 characters')
            write(AUTH,account(a.get()))
            try:forget_login()
            except OSError:messagebox.showwarning('MG Storage','Password changed. The old saved login is invalid but could not be deleted.')
            self.login()
        self.button('Save and sign in again',save);self.button('Sign out',self.login)
    def show(self,page):
        if not self.logged:return
        if expired(read(AUTH)):return self.change()
        self.clear();self.view=page;self.label('   MG Storage     /     '+page,20,GREEN).config(image=self.logo,compound='left')
        bar=Frame(self.area,bg=DARK);bar.pack(anchor='w')
        for n in ['Dashboard','Storage','GitHub','Builds','Backups','System']:self.button(n,lambda x=n:self.show(x),bar)
        self.label('',10,GREEN).config(textvariable=self.disk)
        self.label('',10,MUTED).config(textvariable=self.status)
        v=read(CFG);self.refresh()
        if page=='Dashboard':
            if SERVICE:self.label('',10,GREEN).config(textvariable=self.serviceInfo)
            a=read(AUTH)
            if a['deadline']:
                self.label('Change the default password by '+time.strftime('%b %d, %Y at %H:%M',time.localtime(a['deadline'])),12,'#ffcb89');self.button('Change password',self.change)
            self.label('',12,GREEN).config(textvariable=self.timing)
            self.button('Local retention   /   '+retention_text(v)+'   >',lambda:self.show('Retention'))
            self.label('Repositories   /   '+str(len(v['repos']))+' selected')
            if (HOME/'last-sync.json').exists():
                summary=read(HOME/'last-sync.json')
                self.label('Last sync   /   '+summary['time']+'\n'+summary['summary'],10,MUTED)
            self.button('Choose storage drive',lambda:self.show('Storage'))
            self.label('Powered By MSAPGROUP LLC',10,MUTED)
        elif page=='Retention':
            self.label('Hourly cleanup applies when either limit is exceeded. Protected builds do not count toward the limit. Turn both limits off to keep all.',10,MUTED)
            kind=v.get('archive_mode','none')
            limits=Frame(self.area,bg=DARK);limits.pack(anchor='w')
            def field(caption,values,index):
                Label(limits,text=caption,fg=FG,bg=DARK).pack(side='left')
                box=ttk.Combobox(limits,state='readonly',values=values,width=15)
                box.current(index);box.pack(side='left',padx=6,ipady=3)
                return box
            age=field('Keep files for',['No age limit']+[str(n)+(' day' if n==1 else ' days') for n in AGES],([0]+AGES).index(v['days']))
            count=BooleanVar(value=bool(v.get('latest')))
            Checkbutton(limits,text='Keep latest per repository',variable=count,command=lambda:adjust(),bg=DARK,fg=FG,selectcolor=CARD).pack(side='left')
            latest=field('',LIMITS,LIMITS.index(v.get('latest') or 3))
            enabled=BooleanVar(value=kind!='none')
            toggle=Checkbutton(self.area,text='Offload files before deletion',variable=enabled,command=lambda:adjust(),bg=DARK,fg=FG,activebackground=DARK,activeforeground=GREEN,selectcolor=CARD,font=('Segoe UI',11))
            toggle.pack(anchor='w',pady=4)
            options=Frame(self.area,bg=DARK);options.pack(anchor='w',fill='x')
            old=self.area;self.area=options
            destination=self.combo('Destination type',['Another drive','Network storage'],int(kind=='network'))
            heading=options.winfo_children()[0]
            d=drives();ids=['']+[i for i in d if i!=v['drive']]
            target=v.get('archive_target','')
            if kind=='drive' and target not in ids:ids.append(target)
            volume=self.combo('Archive drive  /  MGStorage > Archive',['Choose a different drive']+[d.get(i,'Offline '+i) for i in ids[1:]],ids.index(target) if target in ids else 0)
            vlabel=options.winfo_children()[2]
            path=self.entry(r'Existing network folder · e.g. \\NAS\Backups',target if kind=='network' else '')
            username=self.entry('Optional network username · leave both fields blank to reuse saved access')
            pwd=self.entry('Network password · stored separately from settings backups',hide=True)
            self.area=old
            def mode_index():
                if not age.current() and not count.get() and not enabled.get():return 0
                return 2+destination.current() if enabled.get() else 1
            def adjust(event=None):
                i=mode_index()
                latest.config(state='readonly' if count.get() else 'disabled')
                toggle.config(state='normal')
                for child in options.winfo_children():
                    child.pack_forget()
                    if i>=2 and (child in (heading,destination) or ((child in (vlabel,volume))==(i==2))):
                        child.pack(anchor='w',pady=2)
                test.pack_forget()
                if i>=2 and kind==['drive','network'][i-2]:
                    test.pack(side='left',pady=5,padx=2)
            for box in (age,destination):box.bind('<<ComboboxSelected>>',adjust)
            def save_rule():
                i=mode_index();days=([0]+AGES)[age.current()]
                new=settings(dict(read(CFG),days=days,latest=LIMITS[latest.current()] if count.get() else 0,archive_mode=['none','none','drive','network'][i],archive_target=ids[volume.current()] if i==2 else path.get()))
                user=username.get().strip();password=pwd.get()
                if i==3 and bool(user)!=bool(password):raise ValueError('Provide both network username and password.')
                if cleanup_enabled(new) and not messagebox.askyesno('Save retention rule',retention_text(new)+'?\n'+('Only verified copies allow local deletion.' if i>=2 else 'Eligible local ZIPs will be permanently deleted without archiving.')):return
                if self.busy:raise ValueError('Wait for the active operation')
                with exclusive():
                    key=HOME/'archive-login.bin'
                    if i==3 and user:atomic(key,protect(json.dumps(dict(path=new['archive_target'],username=user,password=password)).encode(),True))
                    elif i!=3 or new['archive_target']!=target:key.unlink(missing_ok=True)
                    store(new)
                self.status.set('Retention saved · '+retention_text(new));self.show('Retention')
            bar=Frame(self.area,bg=DARK);bar.pack(anchor='w')
            self.button('Save retention',save_rule,bar)
            test=self.button('Test saved destination',lambda:self.job('testarchive',read(CFG)),bar)
            adjust()
            if (HOME/'retention-result.json').exists():
                last=read(HOME/'retention-result.json');self.label(last['time']+'   '+last['summary'],10,MUTED)
        elif page=='Storage':
            d=drives();ids=['']+list(d);names=['None']+list(d.values())
            for k in ('drive','backup'):
                if v[k] not in ids:ids.append(v[k]);names.append('Offline '+v[k])
            self.label('Select the external drive by label and size. Internal data drives can also appear. Windows handles mounting. No formatting is performed.')
            x=self.combo('Build drive',names,ids.index(v['drive']));y=self.combo('Optional backup drive',names,ids.index(v['backup']))
            self.button('Local retention   /   '+retention_text(v)+'   >',lambda:self.show('Retention'))
            def apply():
                new=dict(v,drive=ids[x.current()],backup=ids[y.current()])
                settings(new)
                if not new['drive']:raise ValueError('Choose a build drive')
                if new['days'] and new['days']!=v['days'] and not messagebox.askyesno('Retention','Automatically delete unpinned MG downloads older than this limit?'):return
                root(new['drive'])
                if new['backup']:root(new['backup'])
                self.save(new);self.show(page)
            row=Frame(self.area,bg=DARK);row.pack(anchor='w')
            self.button('Save drive settings',apply,row);self.button('Rescan drives',lambda:self.show(page),row)
            if SERVICE:
                def grant():
                    volumes=drives()
                    cfg=read(CFG)
                    selected=list(dict.fromkeys(x for x in (cfg['drive'],cfg['backup'],cfg['archive_target'] if cfg.get('archive_mode')=='drive' else '') if x))
                    if not selected or any(g not in volumes for g in selected):raise ValueError('Connect the saved drives first.')
                    if not messagebox.askyesno('Service folder permissions','Grant the MG Storage service Modify access to the MGStorage folders on '+', '.join(volumes[g][:2] for g in selected)+'? Use only on NTFS drives.'):return
                    for g in selected:
                        folder=root(g)
                        cmd=str(Path(os.environ['SystemRoot'])/'System32'/'icacls.exe')
                        if subprocess.run([cmd,str(folder),'/grant',r'NT SERVICE\MGStorage:(OI)(CI)M'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW).returncode:
                            raise ValueError('Could not grant service access. Check folder ownership and NTFS permissions.')
                    self.status.set('Service folder permissions updated')
                self.button('Grant service access',grant,row)
        elif page=='GitHub':
            line=Frame(self.area,bg=DARK);line.pack(anchor='w',pady=3)
            Label(line,text='Sync schedule  ',fg=FG,bg=DARK,font=('Segoe UI',10)).pack(side='left')
            x=schedule(v)
            mode=ttk.Combobox(line,state='readonly',width=16,values=['Every (minutes)','Daily (24-hour)','Manual only'])
            mode.current(2 if not x else 1 if isinstance(x,str) else 0);mode.pack(side='left')
            value=ttk.Combobox(line,width=8);value.pack(side='left',padx=6)
            def adjust(event=None):
                i=mode.current()
                value.configure(state='normal',values=['5','10','15','30','60','120','360','720','1440'] if i==0 else [f'{h:02}:00' for h in range(24)])
                value.set(str(x or 15) if i==0 and isinstance(x,int) else '15' if i==0 else (x if isinstance(x,str) else '02:00') if i==1 else '')
                if i==2:value.configure(state='disabled')
            mode.bind('<<ComboboxSelected>>',adjust);adjust()
            def save_time():
                i=mode.current();raw=value.get().strip()
                if i==0 and (not re.fullmatch('[0-9]{1,4}',raw) or not 1<=int(raw)<=1440):raise ValueError('Enter 1 to 1440 minutes.')
                new=settings(dict(read(CFG),sync_schedule=0 if i==2 else int(raw) if i==0 else raw))
                self.save(new);self.status.set('Schedule saved · '+describe(new))
            self.button('Save schedule',save_time,line)
            self.label('',10,GREEN).config(textvariable=self.timing)
            credential=token_state()
            caption={'saved':'Token saved · hidden for privacy · leave blank to reuse','missing':'No saved token · enter a GitHub token with Actions read access','unreadable':'Saved token cannot be opened · check your Windows account'}[credential]
            t=self.entry(caption,hide=True)
            r=self.entry('Selected repositories · comma separated · e.g. website, reports, team/project')
            def submit(mode):
                secret=t.get().strip() or None
                if disconnected() and TOKEN.exists() and not (mode=='link' and secret):
                    self.status.set('Click Reconnect to use the saved token.');return
                waiting='discover' in self.pending or self.active=='discover'
                if mode=='sync' and waiting and not secret:
                    self.job('sync',read(CFG));return
                if not secret and not TOKEN.exists():raise ValueError('Enter a GitHub token first.')
                new=read(CFG)
                if mode in ('link','discover'):new['_input']=r.get().strip()
                if mode=='link' and not new['repos'] and not new['_input']:raise ValueError('Enter a repository or use Add all repositories.')
                if mode=='selected':new=selected_config(new,tree.selection())
                if mode in ('sync','selected'):
                    if secret or r.get().strip():raise ValueError('Save changes with Test and connect or Add all repositories before syncing.')
                if self.job(mode,new,secret):t.delete(0,END)
            row=Frame(self.area,bg=DARK);row.pack(anchor='w')
            self.addButton=self.button('Add all repositories',lambda:submit('discover'),row)
            self.update_add()
            self.button('Test and connect',lambda:submit('link'),row)
            self.button('Sync all',lambda:submit('sync'),row)
            sync_button=self.button('Sync selected',lambda:submit('selected'),row)
            sync_button.config(state='disabled')
            bottom=Frame(self.area,bg=DARK);bottom.pack(side='bottom',anchor='w')
            frame=Frame(self.area,bg=CARD);frame.pack(fill='both',expand=True)
            tree=ttk.Treeview(frame,columns=('repo','result'),show='headings',selectmode='extended',height=8)
            tree.heading('repo',text='Repository ('+str(len(v['repos']))+')');tree.heading('result',text='Latest sync')
            tree.column('repo',width=240);tree.column('result',width=460)
            scroll=ttk.Scrollbar(frame,orient='vertical',command=tree.yview)
            tree.config(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
            self.repoTree=tree
            self.displayRepos=v['repos']
            for name in v['repos']:tree.insert('',END,iid=name,values=(repo_label(name,self.displayRepos),self.events.get(name,'Ready')))
            def detail(event):
                if tree.selection():
                    name=tree.selection()[0];messagebox.showinfo(name,self.events.get(name,'Ready'))
            tree.bind('<Double-1>',detail)
            tree.bind('<<TreeviewSelect>>',lambda event:sync_button.config(state='normal' if tree.selection() else 'disabled'))
            self.button('Test GitHub network',lambda:self.job('probe',read(CFG)),bottom)
            def disconnect():
                if self.active in ('link','discover','resume'):
                    self.status.set('Finish connecting before disconnecting.');return
                pause_github()
                self.pending.clear();self.events.clear()
                self.status.set('GitHub disconnected · token saved')
                self.show('GitHub')
            def remove_selected(event=None):
                chosen=tree.selection()
                if not chosen:raise ValueError('Select one or more repositories in the table first.')
                if self.busy or self.pending:raise ValueError('Wait for the current operation before editing repositories.')
                preview='\n'.join(chosen[:8])+('\n… and '+str(len(chosen)-8)+' more' if len(chosen)>8 else '')
                if not messagebox.askyesno('Delete from MG Storage',f'Delete {len(chosen)} from the sync list?\n\n{preview}\n\nGitHub repositories, downloaded files and the saved token will be kept.'):return
                current=read(CFG)
                self.save(dict(current,repos=[x for x in current['repos'] if x not in chosen]))
                for name in chosen:self.events.pop(name,None)
                self.status.set(f'Deleted {len(chosen)} from the sync list.')
                self.show('GitHub')
            tree.bind('<Delete>',remove_selected)
            self.button('Delete selected',remove_selected,bottom)
            if credential!='saved' and can_recover():
                self.button('Recover previous token',lambda:self.job('recover',read(CFG)),bottom)
            elif TOKEN.exists() and disconnected():
                self.button('Reconnect',lambda:self.job('resume',read(CFG)),bottom)
                Label(bottom,text='Disconnected · token saved',bg=DARK,fg=MUTED).pack(side='left',padx=10)
            else:
                self.button('Disconnect',disconnect,bottom).config(state='normal' if TOKEN.exists() else 'disabled')
        elif page=='Builds':
            if v['drive'] not in drives():return self.label('Connect your selected drive or open Storage.')
            rows=inventory(v,root(v['drive']))
            lookup={item['file'].name:item for item in rows}
            top=Frame(self.area,bg=DARK);top.pack(fill='x')
            Label(top,text='Search',bg=DARK,fg=FG).pack(side='left')
            query=StringVar()
            Entry(top,textvariable=query,width=24,bg=CARD,fg=FG,insertbackground=FG).pack(side='left',padx=7,ipady=5)
            repos=['All repositories']+sorted({item['repo'] for item in rows if item['repo']})
            pick=ttk.Combobox(top,values=repos,state='readonly',width=24);pick.current(0);pick.pack(side='left')
            self.button('Refresh',lambda:self.show(page),top)
            self.button('Retention settings',lambda:self.show('Retention'),top)
            self.label(retention_text(v)+'  ·  Select rows with Ctrl or Shift. Cleanup buttons apply to displayed results.',10,MUTED)
            if (HOME/'retention-result.json').exists():
                last=read(HOME/'retention-result.json')
                self.label(last['time']+'   '+last['summary'],10,GREEN)
            actions=Frame(self.area,bg=DARK);actions.pack(side='bottom',anchor='w')
            frame=Frame(self.area,bg=CARD);frame.pack(fill='both',expand=True)
            grid=ttk.Treeview(frame,columns=('Repository','Build','Size','Downloaded','Status'),show='headings',selectmode='extended')
            for name,width in zip(grid['columns'],(145,300,85,140,115)):
                grid.heading(name,text=name);grid.column(name,width=width,minwidth=60)
            scroll=ttk.Scrollbar(frame,command=grid.yview)
            grid.configure(yscrollcommand=scroll.set)
            scroll.pack(side='right',fill='y');grid.pack(fill='both',expand=True)
            def refresh_rows(*args):
                grid.delete(*grid.get_children())
                q=query.get().strip().casefold()
                for item in rows:
                    name=item['file'].name;repo=item['repo']
                    if pick.current() and repo!=pick.get():continue
                    if q not in (name+' '+repo).casefold():continue
                    prefix='MG-'+repo.replace('/','-')[:60]+'-'
                    title=name[len(prefix):] if repo and name.lower().startswith(prefix.lower()) else name
                    grid.insert('',END,iid=name,values=(repo or 'Unknown',title,size_text(item['stamp'][0]),time.strftime('%Y-%m-%d %H:%M',time.localtime(item['date'])),item['status']))
            query.trace_add('write',refresh_rows);pick.bind('<<ComboboxSelected>>',refresh_rows);refresh_rows()
            def detail(event):
                if grid.selection():messagebox.showinfo('Build filename',grid.selection()[0])
            grid.bind('<Double-1>',detail)
            def pin():
                if self.busy:raise ValueError('Wait for the active transfer')
                names=grid.selection()
                if not names:raise ValueError('Select a build first.')
                with exclusive():
                    for name in names:
                        flag=HOME/('keep-'+lookup[name]['ident'])
                        if flag.exists():flag.unlink()
                        else:flag.touch()
                self.show(page)
            def cleanup(title):
                if self.busy:raise ValueError('Wait for the active transfer')
                expired_only=title=='Clear expired'
                selected=grid.selection() if title=='Delete selected' else grid.get_children()
                plan=cleanup_plan(rows,expired_only,selected)
                if not plan:return messagebox.showinfo(title,'No eligible builds. Protected and untracked files are excluded.')
                size=size_text(sum(x[0] for x in plan.values()))
                action='Archive and verify before removing local copies' if v.get('archive_mode','none')!='none' else 'Permanently delete local copies without archiving'
                preview='\n'.join(list(plan)[:6])
                if len(plan)>6:preview+='\n… and '+str(len(plan)-6)+' more'
                if messagebox.askyesno(title,f'{action}?\n{len(plan)} builds · {size}\n\n{preview}\n\nThese downloads will be skipped on future syncs. GitHub is unchanged.',default='no'):
                    self.job('manualcleanup',dict(v,_plan=plan,_expired=expired_only))
            selection=Frame(self.area,bg=DARK);selection.pack(side='bottom',anchor='w',before=frame)
            self.button('Toggle permanent keep',pin,selection)
            for title in ('Delete selected','Clear expired','Clear all unprotected'):
                self.button(title,lambda t=title:cleanup(t),actions)
            self.button('Open build folder',lambda:os.startfile(str(Path(drives()[v['drive']][:2]+os.sep)/'MGStorage')),selection)
        elif page=='Backups':
            self.label('Seven previous settings copies are retained on this PC. Export a separate copy for recovery. Passwords and tokens are excluded.')
            def export():
                path=filedialog.asksaveasfilename(defaultextension='.json',initialfile='MGStorage-settings.json')
                if path:write(Path(path),read(CFG))
            def restore():
                path=filedialog.askopenfilename(initialdir=HOME,filetypes=[('Settings','*.json')])
                if not path:return
                new=settings(read(Path(path)))
                if messagebox.askyesno('Restore','Restore the sync schedule, drives and repositories? GitHub will pause with its token saved. Automatic deletion will be disabled.'):
                    if self.busy:raise ValueError('Wait for the active operation')
                    with exclusive():
                        restore_settings(new)
                    self.show(page)
            self.button('Export settings',export);self.button('Restore settings',restore)
            self.label('Copy archives and settings to your second drive. Existing ZIPs are skipped. Older backups are retained.')
            if SERVICE:
                plan=HOME/'daily.json'
                enabled=plan.exists() and read(plan).get('enabled')
                def toggle():
                    with exclusive():write(plan,dict(enabled=not enabled))
                    self.show('Backups')
                self.button('Disable daily backup' if enabled else 'Enable daily backup at 02:00',toggle)
            self.button('Back up builds now',lambda:self.job('backup',read(CFG)))
        elif page=='System':
            if SERVICE:
                self.label('',11,GREEN).config(textvariable=self.serviceInfo)
                self.label('Closing this signed-in window cancels the active sync. The service runs again on schedule.',10,MUTED)
                for actions in [[('Start','start'),('Stop','stop'),('Restart','restart')],[('Automatic at boot','auto'),('Manual startup','manual')]]:
                    bar=Frame(self.area,bg=DARK);bar.pack(anchor='w')
                    for caption,op in actions:self.button(caption,lambda x=op:control(x),bar)
                bar=Frame(self.area,bg=DARK);bar.pack(anchor='w')
                self.button('Service log',lambda:os.startfile(str(HOME/'service.log')),bar)
                self.button('Windows Services',lambda:os.startfile('services.msc'),bar)
                self.label('Desktop controls',12)
            else:self.label('Keep the app open and signed in for scheduled transfers.')
            def forget():
                if self.busy:raise ValueError('Wait for the active operation')
                if not messagebox.askyesno('Forget GitHub token','Remove the token saved on this PC? Reconnecting will require entering a token again.'):return
                with exclusive():
                    atomic(HOME/'github.forgotten',b'1')
                    TOKEN.unlink(missing_ok=True)
                    (HOME/'github.paused').unlink(missing_ok=True)
                self.status.set('Saved GitHub token removed')
            actions=Frame(self.area,bg=DARK);actions.pack(anchor='w')
            self.button('Change password',self.change,actions);self.button('Sign out',self.login,actions)
            if TOKEN.exists():self.button('Forget GitHub token',forget,actions)
            desktop=Frame(self.area,bg=DARK);desktop.pack(anchor='w')
            self.button('Restart desktop',lambda:self.stop(True),desktop)
            self.button('Close desktop',self.stop,desktop)
            self.button('Install update',self.install_update,desktop)
            self.label('Version 1.7.1  /  Choose a downloaded MG Storage setup file to upgrade in place.',10,MUTED)
    def install_update(self):
        path=filedialog.askopenfilename(title='Choose a trusted MG Storage installer',filetypes=[('MG Storage setup','MGStorage-Setup-*-x64.exe')])
        if not path:return
        match=re.fullmatch(r'MGStorage-Setup-(\d+\.\d+\.\d+)-x64(?: \(\d+\))?\.exe',Path(path).name,re.I)
        if not match or tuple(map(int,match[1].split('.')))<=(1,7,1):raise ValueError('Choose a newer MG Storage x64 installer.')
        if not messagebox.askyesno('Install update',f'{path}\n\nOnly continue if you trust the source. The file name does not verify the publisher.\n\nLaunch setup and close MG Storage? Active syncs will be canceled.'):return
        if self.busy and self.active not in ('sync','selected'):
            raise ValueError('Finish the active operation before updating.')
        os.startfile(path)
        self.stop()
    def save(self,v):
        if self.busy:raise ValueError('Wait for the active operation')
        with exclusive():store(v)
        self.next=due(v,time.time());self.refresh();self.status.set('Settings saved')
    def refresh(self):
        d=drives();v=read(CFG)
        note='Connect GitHub' if not TOKEN.exists() or not v['repos'] else 'Waiting for drive' if v['drive'] not in d else 'Next sync '+time.strftime('%a %H:%M',time.localtime(self.next)) if self.next>time.time() and self.next!=float('inf') else 'Due now'
        if SERVICE:
            service_text,when=service_info()
            self.serviceInfo.set(service_text)
            if when and schedule(v):note='Next check '+time.strftime('%a %H:%M',time.localtime(when)) if when>time.time() else 'Waiting for service'
            elif schedule(v):note='See System for service status'
        self.timing.set('GitHub disconnected · token saved' if disconnected() and TOKEN.exists() else describe(v)+('   /   '+note if schedule(v) else '   /   Use Sync all'))
        self.disk.set('Build drive   /   '+d.get(v['drive'],'Offline - waiting for drive' if v['drive'] else 'Choose a drive in Storage'))
    def update_add(self):
        if self.logged and self.view=='GitHub' and hasattr(self,'addButton') and self.addButton.winfo_exists():
            waiting='discover' in self.pending
            working=self.active=='discover'
            self.addButton.config(text='Add all queued' if waiting else 'Adding repositories...' if working else 'Add all repositories',state='disabled' if waiting or working else 'normal')
    def activity(self,text):
        self.update_add()
        todo=' then '.join(self.names.get(k,k) for k in self.pending)
        self.status.set(('Queued: '+todo+'  |  ' if todo else '')+text)
    names={'manualcleanup':'Build cleanup','selected':'Sync selected','recover':'Token recovery','testarchive':'Archive test','resume':'Reconnect','sync':'Sync all','discover':'Add all repositories','probe':'Network test','backup':'Backup','cleanup':'Cleanup','link':'Test and connect'}
    def job(self,mode,v,token=None):
        if self.busy:
            if mode in ('discover','sync','selected','probe'):
                follow=mode=='sync' and 'discover' in self.pending
                if mode not in self.pending and (mode!=self.active or follow):
                    self.pending[mode]=(v,token)
                    self.activity(self.names[self.active]+' in progress')
                    return True
            self.activity(self.names[self.active]+' in progress. Please wait.' if mode not in ('discover','sync','selected','probe') else self.names[self.active]+' in progress')
            return False
        if mode in ('sync','selected') and disconnected():raise ValueError('Click Reconnect first.')
        if mode in ('sync','selected') and not TOKEN.exists():raise ValueError('Connect GitHub first')
        if mode=='sync':self.next=due(v,time.time());self.refresh()
        self.active=mode;self.busy=True;self.activity(self.names[mode]+' in progress')
        def worker():
            try:
                closing=getattr(self,'closing',None)
                with exclusive(wait=True,closing=closing):
                    config=v
                    if mode in ('link','discover') and '_input' in v:
                        config=repo_input(v,v['_input'],token or protect(TOKEN.read_bytes(),False).decode()) if v['_input'] else settings(v)
                    report=lambda r,msg:OUT.put(('progress',(r,msg)))
                    if mode=='selected':
                        config=selected_config(read(CFG),v['repos'])
                        result=supervised(config,report,closing)
                    elif mode=='sync' and SERVICE:result=supervised(v,report,closing)
                    else:result=run(config,mode,token,report)
                    if mode=='link':store(config)
                    if mode in ('discover','link'):(HOME/'github.paused').unlink(missing_ok=True)
                OUT.put((mode,result))
            except Exception as e:OUT.put(('error',str(e) if isinstance(e,ValueError) else diagnostic(e) if isinstance(e,(error.URLError,ConnectionError,TimeoutError,ssl.SSLError)) else type(e).__name__+' during '+mode+' (code '+str(getattr(e,'errno','unknown'))+')'))
        self.worker=threading.Thread(target=worker,daemon=mode in ('probe','discover','link'))
        self.worker.start()
        return True
    def tick(self):
        self.w.after(1000,self.tick)
        while not OUT.empty():
            m,s=OUT.get()
            if m=='progress':
                r,msg=s;self.events[r]=msg
                if self.logged and self.view=='GitHub' and self.repoTree.exists(r):
                    self.repoTree.item(r,values=(repo_label(r,getattr(self,'displayRepos',())),msg))
                self.activity(repo_label(r)+' · '+msg)
                continue
            finished=self.active
            self.active=None;self.busy=False
            if m=='error' and finished in ('discover','link'):
                self.pending.pop('sync',None)
                self.pending.pop('selected',None)
            self.activity(s)
            if m in ('discover','link','sync','resume','recover'):self.next=due(read(CFG),time.time());self.refresh()
            if m in ('discover','link','resume','recover') and self.logged and self.view=='GitHub':self.show('GitHub')
            if self.logged and ((m in ('probe','error') and self.view=='GitHub') or (m in ('testarchive','error') and self.view=='Retention')):messagebox.showinfo('MG Storage',s)
            if self.logged and self.view in ('Builds','Dashboard') and m in ('sync','selected','manualcleanup'):self.show(self.view)
            if not self.pending:return
        if not self.logged:return
        if expired(read(AUTH)):
            if self.view!='Password':self.change()
            return
        now=time.time()
        if now-self.last>5:self.last=now;self.refresh()
        if self.busy:return
        if getattr(self,'pending',None):
            mode=next(iter(self.pending))
            draft,secret=self.pending.pop(mode)
            fresh=read(CFG)
            if mode=='selected':
                if disconnected() or not TOKEN.exists() or not set(draft['repos']).issubset(fresh['repos']):
                    self.status.set('Selection or connection changed. Select the repositories again.');return
                fresh=selected_config(fresh,draft['repos'])
            if mode=='discover':fresh['_input']=draft.get('_input','')
            if not TOKEN.exists() and not secret and mode in ('sync','discover'):
                self.status.set('Connect GitHub before retrying.');return
            self.job(mode,fresh,secret);return
        v=read(CFG)
        if SERVICE:return
        if not disconnected() and schedule(v) and now>=self.next and TOKEN.exists() and v['repos'] and v['drive'] and v['drive'] in drives():
            self.job('sync',v)
        if now>=getattr(self,'clean',0) and not self.busy and cleanup_enabled(v) and v['drive'] in drives():
            self.clean=now+3600;self.job('cleanup',v)
    def stop(self,restart=False):
        if self.closing.is_set():return
        self.closing.set();self.pending.clear()
        if SERVICE and self.logged:
            try:cancel_current()
            except OSError:messagebox.showwarning('MG Storage','The service could not be notified. Its current sync may finish.')
        if getattr(self,'tray',None):self.tray.close()
        if getattr(self,'active',None) in ('sync','selected') and hasattr(self,'worker'):
            self.worker.join(timeout=3)
        self.w.destroy()
        if restart:
            lock.close()
            subprocess.Popen([str(Path(__file__).with_name('MGStorage.exe'))])
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--sync-worker':sys.exit(child_sync(sys.argv[2]))
    import msvcrt
    if 'restart' in sys.argv:time.sleep(1)
    if SERVICE:
        try:migrate()
        except Exception as exc:
            messagebox.showerror('MG Storage','Could not open service settings. Sign in with the Windows account that installed MG Storage. '+str(exc));sys.exit(1)
    HOME.mkdir(exist_ok=True,parents=True)
    lock=(HOME/'instance.lock').open('a+b')
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        if not activate_console():messagebox.showinfo('MG Storage','MG Storage is already running.')
        sys.exit()
    if not CFG.exists():store(dict(drive='',backup='',days=0,repos=[]))
    if not AUTH.exists():
        if (HOME/'ready').exists():
            messagebox.showerror('MG Storage','Cannot access the saved administrator account. Check ServiceData permissions and sign in with the original Windows account.')
            sys.exit(1)
        write(AUTH,account('mgstorage',True))
    if SERVICE:(HOME/'ready').touch()
    w=Tk();App(w);w.mainloop()
