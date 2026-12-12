import sys,os,ctypes,ssl,hashlib,tkinter as tk,zipfile,msvcrt
from pathlib import Path
assert sys.version_info[:3]>=(3,15,3) and sys.maxsize>2**32
base=Path(__file__).parent
assert Path(sys.executable).parent==base/'runtime'
compile((base/'storage.py').read_bytes(),'storage.py','exec')
w=tk.Tk();w.withdraw()
icon=tk.PhotoImage(file=str(base/'mg.png'))
assert icon.width()==256
w.destroy()
for lock in (Path(os.environ['LOCALAPPDATA'])/'MGStorage'/'instance.lock',base.parent/'ServiceData'/'instance.lock'):
    if lock.exists():
        with lock.open('a+b') as f:
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:sys.exit(23)
for name in ('service.py','service_admin.py'):
    compile((base/name).read_bytes(),name,'exec')
