from pathlib import Path
from struct import pack as P
png=Path('mg.png').read_bytes()
Path('mg.ico').write_bytes(P('<HHHBBBBHHII',0,1,1,0,0,0,0,1,32,len(png),22)+png)
group=P('<HHHBBBBHHIH',0,1,1,0,0,0,0,1,32,len(png),1)
manifest=b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0"><assemblyIdentity version="1.1.0.0" processorArchitecture="amd64" name="MSAPGROUP.MGStorage" type="win32"/><trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo></assembly>'''
def pad(b):return b+b'\0'*(-len(b)%4)
def block(k,v=b'',kids=b'',t=1):
 b=pad(P('<HHH',0,len(v)//(2 if t else 1),t)+(k+'\0').encode('utf-16le'))+pad(v)+kids
 return P('<H',len(b))+b[2:]
texts={'CompanyName':'MSAPGROUP LLC','FileDescription':'MG Storage for Windows','ProductName':'MG Storage','FileVersion':'1.1.0.0','ProductVersion':'1.1.0.0'}
v=block('VS_VERSION_INFO',P('<13I',0xfeef04bd,65536,65537,0,65537,0,63,0,0x40004,1,0,0,0),block('StringFileInfo',kids=block('040904B0',kids=b''.join(block(k,(s+'\0').encode('utf-16le')) for k,s in texts.items())))+block('VarFileInfo',kids=block('Translation',P('<HH',1033,1200),t=0)),0)
items=[(3,png),(14,group),(16,v),(24,manifest)]
def directory(n):return P('<IIHHHH',0,0,0,0,0,n)
b=directory(4);nodes=data=b''
for i,(typ,raw) in enumerate(items):
 a=48+64*i
 b+=P('<II',typ,0x80000000+a)
 nodes+=directory(1)+P('<II',1,0x80000000+a+24)+directory(1)+P('<II',1033,a+48)+P('<IIII',61440+304+len(data),len(raw),0,0)
 data+=pad(raw)
Path('resource.bin').write_bytes(b+nodes+data)
