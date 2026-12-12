typedef unsigned short W;
typedef unsigned int U;
typedef void *P;
typedef long long I;
extern int MessageBoxW(P,W*,W*,U);
extern U GetModuleFileNameW(P,W*,U);
extern void ExitProcess(U) __attribute__((noreturn));
extern U GetFileAttributesW(W*);
extern int SHGetFolderPathW(P,int,P,U,W*);
extern W *lstrcpyW(W*,const W*);
extern W *lstrcatW(W*,const W*);
extern int RegGetValueW(P,W*,W*,U,U*,W*,U*);
extern U WaitForSingleObject(P,U);
extern int GetExitCodeProcess(P,U*);
extern int CloseHandle(P);
extern int CreateProcessW(W*,W*,P,P,int,U,P,W*,P,P);
static W self[2048],local[1024],path[2048],cmd[8192];
static W title[]=L"MG Storage  |  MSAPGROUP LLC";
static void fail(W *s){MessageBoxW(0,s,title,16);ExitProcess(1);}
static U run(W* args,int wait){
 unsigned char si[104]={104};struct {P process,thread;U x,y;} pi;
 lstrcpyW(cmd,L"\"");lstrcatW(cmd,path);lstrcatW(cmd,L"\" ");lstrcatW(cmd,args);
 if(!CreateProcessW(path,cmd,0,0,0,0,0,local,si,&pi))return 1;
 U status=0;
 if(wait){WaitForSingleObject(pi.process,0xffffffffu);GetExitCodeProcess(pi.process,&status);}
 CloseHandle(pi.process);CloseHandle(pi.thread);return status;
}
void start(){
 U n=GetModuleFileNameW(0,self,2048);
 if(!n||n>=1000)fail(L"Unable to find the installation folder.");
 while(n && self[n-1]!=92)n--;
 self[n]=0;
 lstrcpyW(local,self);lstrcpyW(path,self);lstrcatW(path,L"runtime\\pythonw.exe");
 static W args[4096];lstrcpyW(args,L"-I -B \"");lstrcatW(args,self);lstrcatW(args,L"storage.py\"");
 if(run(args,1))fail(L"MG Storage stopped unexpectedly. Run Setup again to repair the local runtime.");
 ExitProcess(0);
}
