<#
    Starts the Alamein street map and opens it in Google Chrome.

    Double-click run_map.bat, or from PowerShell:

        powershell -ExecutionPolicy Bypass -File run_map.ps1

    What it does:
      * finds Python 3, which the project already needs;
      * starts a small web server for this folder on the first free port
        between 8000 and 8010 (or on -Port when you pass one);
      * waits until that server really answers, not just until it was started;
      * opens map/index.html in Chrome, or in the default browser when Chrome
        is not installed, and says so;
      * keeps the server in this window, so closing the window stops it.

    Options:
      -Port <number>  use that port instead of picking one (fails if it is busy)
      -NoBrowser      start the server only, without opening a browser
#>
[CmdletBinding()]
param(
    [int]$Port = 0,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
if (-not $root) { $root = Split-Path -Parent $MyInvocation.MyCommand.Path }
$page = Join-Path (Join-Path $root 'map') 'index.html'

function Write-Note([string]$Text) {
    Write-Host "  $Text"
}

function Find-Python {
    $candidates = @(
        @{ Name = 'python';  Prefix = @() },
        @{ Name = 'py';      Prefix = @('-3') },
        @{ Name = 'python3'; Prefix = @() }
    )
    foreach ($candidate in $candidates) {
        $command = Get-Command $candidate.Name -ErrorAction SilentlyContinue
        if (-not $command) { continue }
        # The Microsoft Store stub for "python" opens the Store instead of
        # running anything, so it does not count as Python.
        if ($command.Source -like '*\WindowsApps\python*.exe') { continue }
        $argumentList = @($candidate.Prefix) + @('-c', 'import sys; print(sys.version_info[0])')
        $answer = & $command.Source @argumentList 2>$null
        if ($LASTEXITCODE -eq 0 -and "$answer".Trim() -eq '3') {
            return @{ Exe = $command.Source; Prefix = $candidate.Prefix }
        }
    }
    return $null
}

function Test-FreePort([int]$Number) {
    try {
        $listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $Number)
        $listener.Start()
        $listener.Stop()
        return $true
    } catch {
        return $false
    }
}

# A map server left over from an earlier run, so a second double-click does not
# start a second copy on another port.
function Get-RunningMapPort {
    foreach ($number in 8000..8010) {
        if (Test-FreePort $number) { continue }
        try {
            $response = Invoke-WebRequest -Uri "http://127.0.0.1:$number/map/index.html" -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200 -and $response.Content -match 'Alamein street route finder') {
                return $number
            }
        } catch { }
    }
    return 0
}

function Find-Chrome {
    $paths = @(
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
        "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
    )
    foreach ($path in $paths) {
        if ($path -and (Test-Path -LiteralPath $path)) { return $path }
    }
    $key = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe'
    if (Test-Path $key) {
        $registered = (Get-ItemProperty -Path $key).'(default)'
        if ($registered -and (Test-Path -LiteralPath $registered)) { return $registered }
    }
    $command = Get-Command 'chrome.exe' -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    return $null
}

function Open-Map([string]$Address, [string]$Chrome) {
    if ($Chrome) {
        Start-Process -FilePath $Chrome -ArgumentList @('--new-window', $Address)
        return
    }
    Write-Note 'Google Chrome was not found on this computer, so the map opens in'
    Write-Note 'your default browser instead.'
    try {
        Start-Process $Address
    } catch {
        Write-Note "No browser could be opened automatically. The address is $Address"
    }
}

Write-Host ''
Write-Host 'Alamein street routes' -ForegroundColor Cyan
Write-Host ''

if (-not (Test-Path -LiteralPath $page)) {
    Write-Note 'map/index.html is missing next to this script.'
    Write-Note 'Run run_map.bat from the project folder (the one with src and map in it).'
    exit 1
}

$chrome = Find-Chrome
$python = Find-Python

if (-not $python) {
    Write-Note 'Python 3 was not found, so the local server cannot start.'
    Write-Note 'The map also works without a server, so opening the file itself.'
    $full = (Resolve-Path -LiteralPath $page).ProviderPath
    $address = [System.Uri]$full
    if ($address.IsAbsoluteUri) { $address = $address.AbsoluteUri } else { $address = 'file://' + ($full -replace '\\', '/') }
    if (-not $NoBrowser) { Open-Map $address $chrome }
    Write-Note "Address: $address"
    exit 0
}

if ($Port -le 0) {
    $already = Get-RunningMapPort
    if ($already -gt 0) {
        $address = "http://127.0.0.1:$already/map/index.html"
        Write-Note "The map is already running on port $already."
        if (-not $NoBrowser) { Open-Map $address $chrome }
        Write-Note "Address: $address"
        exit 0
    }
}

if ($Port -gt 0) {
    if (-not (Test-FreePort $Port)) {
        Write-Note "Port $Port is already used by another program."
        Write-Note 'Run run_map.bat without a port to let it pick a free one, or'
        Write-Note 'close whatever is using that port and run it again.'
        exit 1
    }
    $chosen = $Port
} else {
    $chosen = 0
    foreach ($number in 8000..8010) {
        if (Test-FreePort $number) { $chosen = $number; break }
    }
    if ($chosen -eq 0) {
        Write-Note 'Every port from 8000 to 8010 is in use, so the map server'
        Write-Note 'cannot start. Close one of them and run this again.'
        exit 1
    }
}

$address = "http://127.0.0.1:$chosen/map/index.html"
$serverArgs = @($python.Prefix) + @(
    '-m', 'http.server', "$chosen", '--bind', '127.0.0.1', '--directory', $root
)
$server = Start-Process -FilePath $python.Exe -ArgumentList $serverArgs `
    -WorkingDirectory $root -NoNewWindow -PassThru

$ready = $false
$deadline = (Get-Date).AddSeconds(20)
while ((Get-Date) -lt $deadline) {
    if ($server.HasExited) { break }
    try {
        $response = Invoke-WebRequest -Uri $address -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -eq 200) { $ready = $true; break }
    } catch {
        Start-Sleep -Milliseconds 300
    }
}

if (-not $ready) {
    Write-Note 'The map server did not answer, so the page was not opened.'
    if ($server.HasExited) {
        Write-Note "Python stopped with exit code $($server.ExitCode)."
        Write-Note 'Run the same command by hand to see why:'
        Write-Note "  $($python.Exe) $($serverArgs -join ' ')"
    } else {
        Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
        Write-Note "Nothing was left running on port $chosen."
    }
    exit 1
}

Write-Note "The map is running on port $chosen."
if (-not $NoBrowser) { Open-Map $address $chrome }
Write-Note "Address: $address"
Write-Note 'Close this window to stop the server.'

try {
    $server.WaitForExit()
} finally {
    if ($server -and -not $server.HasExited) {
        Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
    }
}
