libs={'kernel32':['GetModuleFileNameW','ExitProcess','GetFileAttributesW','lstrcpyW','lstrcatW','CreateProcessW','WaitForSingleObject','GetExitCodeProcess','CloseHandle'],'user32':['MessageBoxW'],'shell32':['SHGetFolderPathW'],'advapi32':['RegGetValueW']}
print('.section .idata$2,"aw"\nbase:')
for l in libs:print(f'.long orig{l}-base+0xe000,0,0,lib{l}-base+0xe000,iat{l}-base+0xe000')
print('.zero 20')
for l,fs in libs.items():
 print(f'lib{l}: .asciz "{l}.dll"')
 for f in fs:print(f'.balign 2\nh{f}: .short 0\n.asciz "{f}"')
 for table in ['orig','iat']:
  print(f'.balign 8\n{table}{l}:')
  for f in fs:print(f'{table}{f}: .quad h{f}-base+0xe000')
  print('.quad 0')
print('.text')
for fs in libs.values():
 for f in fs:print(f'.global {f}\n{f}: jmp *iat{f}(%rip)')
