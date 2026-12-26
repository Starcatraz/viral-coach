Unicode True
RequestExecutionLevel user
!include "MUI2.nsh"
!include "FileFunc.nsh"
Name "Viral Coach"
OutFile "Viral-Coach-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\ViralCoach"
Icon "coach.ico"
UninstallIcon "coach.ico"
SetCompressor /SOLID lzma
!define MUI_ICON "coach.ico"
!define MUI_UNICON "coach.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Install Viral Coach"
!define MUI_WELCOMEPAGE_TEXT "Install Viral Coach with desktop and Start menu shortcuts. No Python installation or administrator access needed.$\r$\n$\r$\nOpen Setup & costs to get started. Uninstalling leaves your local data in place."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Viral Coach.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "Viral Coach"
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "dist\Viral Coach\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  StrCmp $INSTDIR "$LOCALAPPDATA\Programs\ViralCoach" standard
    CreateShortcut "$INSTDIR\Viral Coach.lnk" "$INSTDIR\Viral Coach.exe"
    Goto done
  standard:
    CreateShortcut "$DESKTOP\Viral Coach.lnk" "$INSTDIR\Viral Coach.exe"
    CreateShortcut "$SMPROGRAMS\Viral Coach.lnk" "$INSTDIR\Viral Coach.exe"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ViralCoach" "DisplayName" "Viral Coach"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ViralCoach" "DisplayIcon" "$INSTDIR\Viral Coach.exe"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ViralCoach" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ViralCoach" "DisplayVersion" "0.4.2"
  done:
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  StrCmp $INSTDIR "$LOCALAPPDATA\Programs\ViralCoach" standard
    Delete "$INSTDIR\Viral Coach.lnk"
    Goto files
  standard:
    Delete "$DESKTOP\Viral Coach.lnk"
    Delete "$SMPROGRAMS\Viral Coach.lnk"
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ViralCoach"
  files:
    !include "filelist.nsh"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir "$INSTDIR"
SectionEnd
