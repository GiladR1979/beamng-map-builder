[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Build,
    [Parameter(Mandatory)][string]$GameRoot,
    [string]$TestParent="$env:LOCALAPPDATA",
    [switch]$Record
)
$ErrorActionPreference='Stop'
$dir=(Resolve-Path -LiteralPath $Build).Path
$exe=Join-Path $GameRoot "Bin64/BeamNG.drive.x64.exe"
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Check GameRoot" }
if ($TestParent -notmatch '^[a-zA-Z]:[\\/][^\s"]+$') { throw "Choose a writable TestParent without spaces" }
if (Get-Process -Name BeamNG.drive.x64 -ErrorAction SilentlyContinue) { throw "An existing game session is running" }
$cfg=Get-Content -LiteralPath "$dir/test.json" -Raw | ConvertFrom-Json
$key=$cfg.key
if ($key -cnotmatch '^[a-z][a-z0-9_]{2,35}$' -or $cfg.folder -ne 'frames') { throw 'Invalid test config' }
if ((Get-FileHash -LiteralPath "$dir/$key.zip").Hash -ne $cfg.sha256) { throw 'Map hash mismatch' }
if ($Record -and $cfg.cars.Count -eq 0) { throw "Supply at least one route to record a drive" }
$profile=Join-Path $TestParent ("MapQA-"+[guid]::NewGuid().ToString("N"))
$testUser="$profile/current"
New-Item -ItemType Directory "$testUser/mods","$testUser/settings","$testUser/lua/ge/extensions","$testUser/frames" | Out-Null
Copy-Item -LiteralPath "$dir/$key.zip" -Destination "$testUser/mods/"
$lua=Get-Content -Raw -LiteralPath "$PSScriptRoot/mapPreview.lua"
$lua.Replace("__LEVEL__",$key) | Set-Content -LiteralPath "$testUser/lua/ge/extensions/mapPreview.lua" -Encoding ascii
$cfg | Add-Member -MemberType NoteProperty -Name pilot -Value (!$Record) -Force
$cfg | ConvertTo-Json -Depth 16 -Compress | Set-Content -LiteralPath "$testUser/drive-route.json" -Encoding ascii
@{AudioMasterVol=0;fpsLimitEnabled=$true;fpsLimit=12;fpsLimitBackgroundEnabled=$true;fpsLimitBackground=12;disableModsAfterUpdate=$false} | ConvertTo-Json | Set-Content -LiteralPath "$testUser/settings/settings.json" -Encoding ascii
"Isolated test folder $testUser"
$flags="-headless -nosfx -noninteractive -dont-grab-window-focus -nosteam"
$timer=[Diagnostics.Stopwatch]::StartNew()
$p=Start-Process -WindowStyle Hidden -FilePath $exe -WorkingDirectory "$GameRoot/Bin64" -ArgumentList "$flags -userpath $profile/ -level $key -vehicle vivace -onLevelLoad_ext mapPreview" -PassThru
$p.PriorityClass="BelowNormal"
while (!$p.WaitForExit(400)) {
    $p.Refresh()
    if ($p.MainWindowHandle -ne [IntPtr]::Zero -or $timer.Elapsed.TotalSeconds -gt (180+6*$cfg.duration)) {
        $p.Kill()
        throw "Stopped the isolated run after a window or timeout"
    }
}
"Engine exit $($p.ExitCode)"
$log=Get-Content -LiteralPath "$testUser/beamng.log" -Raw
if ($p.ExitCode -ne 0 -or $log -match '\|E\|' -or $log -notmatch "with output HEADLESS" -or
    $log -notmatch "Using default audio device: SFX Null Device" -or
    $log -match 'Using default audio device: (?!SFX Null Device)' -or
    $log -notmatch "This part of shutdown procedure took" -or
    $log -notmatch "surface rays $($cfg.rays.Count) failures 0") { throw 'Inspect engine log before accepting the result' }
$required=if ($cfg.cars.Count) { "track.json" } else { "spawn.jpg" }
if (!(Test-Path -LiteralPath "$testUser/frames/$required")) { throw 'Capture incomplete' }
$result=Join-Path $dir ("test-"+[guid]::NewGuid().ToString("N").Substring(0,8))
Copy-Item -LiteralPath "$testUser/frames" -Destination $result -Recurse
Copy-Item -LiteralPath "$testUser/beamng.log" -Destination $result
"Headless display and null audio verified. Passed $($cfg.rays.Count) collision probes."
"Results $result"
