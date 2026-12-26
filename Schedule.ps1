#Requires -Version 5.1
[CmdletBinding(SupportsShouldProcess, ConfirmImpact='High')]
param()
$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Set up the local .venv first. See README.md.' }
$runner = Join-Path $PSScriptRoot 'run.py'
$config = Join-Path $PSScriptRoot 'data\settings.toml'
if (!(Test-Path -LiteralPath $config)) { throw 'Run setup.py before scheduling.' }
$at = & $python -B -c "import sys,tomllib; print(tomllib.load(open(sys.argv[1],'rb'))['finder']['send_at'])" $config
if ($LASTEXITCODE -ne 0 -or $at -notmatch '^([01]\d|2[0-3]):[0-5]\d$') { throw 'Check send_at in settings.toml.' }
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute $python -Argument ('-B "' + $runner + '" send') -WorkingDirectory $PSScriptRoot
$daily = New-ScheduledTaskTrigger -Daily -At ([DateTime]::Today.Add([TimeSpan]::ParseExact($at,'hh\:mm',$null)))
$login = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$options = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
if ($PSCmdlet.ShouldProcess("Viral Coach Finder at $at and sign-in", 'Enable real private Telegram delivery')) {
    Register-ScheduledTask -TaskName 'Viral Coach Finder' -Action $action -Trigger @($daily,$login) -Principal $principal -Settings $options
}
