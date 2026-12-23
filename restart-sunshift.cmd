@echo off
setlocal
cd /d "%~dp0"
set "SUNSHIFT_RESTART_ROOT=%CD%\"
echo Checking for older SunShift listeners. Unrelated processes will not be stopped.
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $root=$env:SUNSHIFT_RESTART_ROOT; $listeners=Get-NetTCPConnection -State Listen; $ids=@($listeners | Select-Object -ExpandProperty OwningProcess -Unique); foreach($processId in $ids){ $p=Get-CimInstance Win32_Process -Filter ('ProcessId='+$processId); if($null -eq $p){continue}; $cmd=[string]$p.CommandLine; $exe=[string]$p.ExecutablePath; $ours=$cmd.IndexOf($root,[StringComparison]::OrdinalIgnoreCase) -ge 0 -or $exe.StartsWith($root,[StringComparison]::OrdinalIgnoreCase); $server=$cmd -match '(?i)backend\.serve|backend\.app\.main:app|http\.server|[\\/]vite(?:\.js|[\\/]|\s)'; if($ours -and $server -and $p.Name -match '^(pythonw?|node)\.exe$'){ $ports=($listeners | Where-Object OwningProcess -eq $processId | Select-Object -ExpandProperty LocalPort -Unique) -join ', '; Write-Host ('Stopping SunShift PID '+$processId+' on port(s) '+$ports); Stop-Process -Id $processId -ErrorAction Stop } }; Start-Sleep -Seconds 2"
if errorlevel 1 (
  echo Could not safely inspect or stop old servers. No restart attempted.
  pause
  exit /b 1
)
if /i "%~1"=="lan" (
  call "%~dp0start-sunshift-lan.cmd"
) else (
  call "%~dp0start-sunshift.cmd"
)
