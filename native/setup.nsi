Unicode true
Target amd64-unicode
!include "MUI2.nsh"
Name "MG Storage"
OutFile "../MGStorage-Setup-1.7.0-x64.exe"
InstallDir "$PROGRAMFILES64\MSAPGROUP\MG Storage"
RequestExecutionLevel admin
SetCompressor zlib
VIProductVersion "1.7.0.0"
VIAddVersionKey "ProductName" "MG Storage"
VIAddVersionKey "CompanyName" "MSAPGROUP LLC"
VIAddVersionKey "FileDescription" "MG Storage offline setup"
VIAddVersionKey "FileVersion" "1.7.0"
VIAddVersionKey "LegalCopyright" "MSAPGROUP LLC"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\MSAPGROUP.MGStorage"
!define MUI_ICON "mg.ico"
!define MUI_UNICON "mg.ico"
!define MUI_WELCOMEPAGE_TITLE "MG Storage for Windows 11"
!define MUI_WELCOMEPAGE_TEXT "Installs the automatic Windows service, desktop console and private Python runtime. Use the Windows administrator account that will manage this PC.$\r$\n$\r$\nUpgrading? Close the desktop console and install over the existing version. Do not uninstall first. Your settings and external files will be preserved.$\r$\n$\r$\nPowered By MSAPGROUP LLC"
Function .onInit
 StrCpy $INSTDIR "$PROGRAMFILES64\MSAPGROUP\MG Storage"
FunctionEnd
Function un.onInit
 StrCpy $INSTDIR "$PROGRAMFILES64\MSAPGROUP\MG Storage"
FunctionEnd
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "Open MG Storage Service Console from Start. Upgrades keep existing settings and downloads. Sign in with admin / mgstorage on a new installation. Change the default password within 48 hours. Existing passwords stay unchanged.$\r$\n$\r$\nSelect Storage to configure the external drive."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Section "MG Storage and Python 3.15.3 (required)"
 SectionIn RO
 SetRegView 64
 SetShellVarContext all
 SetOutPath "$INSTDIR"
 RMDir /r "$INSTDIR\stage"
 SetOutPath "$INSTDIR\stage"
 File "MGStorage.exe"
 File "storage.py"
 File "service.py"
 File "service_admin.py"
 File "preflight.py"
 File "upgrade.py"
 File "mg.png"
 File "mg.ico"
 SetOutPath "$INSTDIR\stage\runtime"
 File /r "runtime\*.*"
 SetOutPath "$INSTDIR\stage"
 retrycheck:
 DetailPrint "Checking bundled Python, graphics and application files..."
 ClearErrors
 ExecWait '"$INSTDIR\stage\runtime\pythonw.exe" -I -B "$INSTDIR\stage\preflight.py"' $0
 IfErrors failed
 StrCmp $0 23 busy
 StrCmp $0 0 proceed failed
 busy:
 MessageBox MB_RETRYCANCEL|MB_ICONINFORMATION "Exit MG Storage using the MG shield in the tray or the X button, then choose Retry to continue upgrading. Your settings and downloads stay in place." IDRETRY retrycheck
 Abort
 failed:
 MessageBox MB_ICONSTOP "The bundled runtime check failed. No application files were replaced."
 Abort
 proceed:
 StrCpy $8 0
 ExecWait '"$INSTDIR\stage\runtime\pythonw.exe" -I -B "$INSTDIR\stage\service_admin.py" running' $8
 IfFileExists "$INSTDIR\bundle\service_admin.py" 0 prepare
 ClearErrors
 ExecWait '"$INSTDIR\bundle\runtime\pythonw.exe" -I -B "$INSTDIR\bundle\service_admin.py" stop' $0
 IfErrors blocked
 StrCmp $0 0 prepare blocked
 prepare:
 waitold:
 DetailPrint "Waiting for MG Storage to exit and checking the saved login..."
 ClearErrors
 ExecWait '"$INSTDIR\stage\runtime\pythonw.exe" -I -B "$INSTDIR\stage\upgrade.py" prepare' $0
 IfErrors accountfail
 StrCmp $0 0 swap
 StrCmp $0 23 0 accountfail
 MessageBox MB_RETRYCANCEL|MB_ICONINFORMATION "MG Storage files are still in use. Exit the MG shield from the tray and choose Retry. If the files remain busy, cancel and restart Windows." IDRETRY waitold
 Goto recoverold
 accountfail:
 MessageBox MB_ICONSTOP "Setup cannot verify the existing administrator record. No app files were replaced. Use the original Windows administrator account."
 recoverold:
 IfFileExists "$INSTDIR\bundle\service_admin.py" 0 halted
 StrCmp $8 1 0 halted
 ExecWait '"$INSTDIR\bundle\runtime\pythonw.exe" -I -B "$INSTDIR\bundle\service_admin.py" start' $0
 halted:
 Abort
 swap:
 SetOutPath "$INSTDIR"
 IfFileExists "$INSTDIR\previous-bundle\*.*" blocked
 IfFileExists "$INSTDIR\bundle\*.*" 0 fresh
 ClearErrors
 Rename "$INSTDIR\bundle" "$INSTDIR\previous-bundle"
 IfErrors blocked
 fresh:
 ClearErrors
 Rename "$INSTDIR\stage" "$INSTDIR\bundle"
 IfErrors rollback
 ClearErrors
 ExecWait '"$INSTDIR\bundle\runtime\pythonw.exe" -I -B "$INSTDIR\bundle\upgrade.py" verify' $0
 IfErrors rollbacknew
 StrCmp $0 0 register
 rollbacknew:
 Rename "$INSTDIR\bundle" "$INSTDIR\stage"
 Goto rollback
 register:
 ClearErrors
 ExecWait '"$INSTDIR\bundle\runtime\pythonw.exe" -I -B "$INSTDIR\bundle\service_admin.py" install' $0
 IfErrors undo
 StrCmp $0 0 installed undo
 installed:
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 CreateShortcut "$SMPROGRAMS\MG Storage Service Console.lnk" "$INSTDIR\bundle\MGStorage.exe"
 WriteRegStr HKLM "${KEY}" "DisplayName" "MG Storage Service Console"
 WriteRegStr HKLM "${KEY}" "DisplayIcon" "$INSTDIR\bundle\MGStorage.exe,0"
 WriteRegStr HKLM "${KEY}" "InstallLocation" "$INSTDIR"
 WriteRegStr HKLM "${KEY}" "DisplayVersion" "1.7.0"
 WriteRegStr HKLM "${KEY}" "Publisher" "MSAPGROUP LLC"
 WriteRegStr HKLM "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegDWORD HKLM "${KEY}" "NoModify" 1
 WriteRegDWORD HKLM "${KEY}" "NoRepair" 1
 IfErrors undo
 IfFileExists "$INSTDIR\previous-bundle\MGStorage.exe" 0 +2
 RMDir /r "$INSTDIR\previous-bundle"
 Goto done
 undo:
 ExecWait '"$INSTDIR\bundle\runtime\pythonw.exe" -I -B "$INSTDIR\bundle\service_admin.py" remove' $0
 RMDir /r "$INSTDIR\bundle"
 rollback:
 Rename "$INSTDIR\previous-bundle" "$INSTDIR\bundle"
 IfFileExists "$INSTDIR\bundle\service_admin.py" 0 blocked
 ExecWait '"$INSTDIR\bundle\runtime\pythonw.exe" -I -B "$INSTDIR\bundle\service_admin.py" install' $0
 blocked:
 MessageBox MB_ICONSTOP "Could not install MG Storage. Close the app and check permissions and free space on your system drive."
 Abort
 done:
SectionEnd
Section "Desktop shortcut"
 CreateShortcut "$DESKTOP\MG Storage Service Console.lnk" "$INSTDIR\bundle\MGStorage.exe"
SectionEnd
Section "Uninstall"
 SetRegView 64
 SetShellVarContext all
 ClearErrors
 ExecWait '"$INSTDIR\bundle\runtime\pythonw.exe" -I -B "$INSTDIR\bundle\service_admin.py" remove' $0
 IfErrors unfailed
 StrCmp $0 0 removed
 unfailed:
 MessageBox MB_ICONSTOP "Could not remove the Windows service. Close MG Storage and try again."
 Abort
 removed:
 ClearErrors
 Delete "$INSTDIR\bundle\MGStorage.exe"
 IfErrors 0 +3
 MessageBox MB_ICONSTOP "Close MG Storage before uninstalling."
 Abort
 Delete "$SMPROGRAMS\MG Storage Service Console.lnk"
 Delete "$DESKTOP\MG Storage Service Console.lnk"
 Delete "$SMSTARTUP\MG Storage Service Console.lnk"
 Delete "$INSTDIR\ServiceData\github.bin"
 Delete "$INSTDIR\ServiceData\archive-login.bin"
 DeleteRegKey HKLM "${KEY}"
 RMDir /r "$INSTDIR\bundle"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
SectionEnd
