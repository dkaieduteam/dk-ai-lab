[CmdletBinding()]
param(
    [switch]$DryRun     # 설치하지 않고 할 일만 보여 준다 (확인용)
)
# 수집 도구 설치 창 — 사전 점검 창의 "설치 시작"이 Install-Tools.cmd 로 연다.
# 없는 것만 차례로 설치한다 : Python(사용자 설치) → Node.js(관리자 권한 없이) → 수집 도구(web-collecter\scripts\setup.ps1)
# 이 파일은 UTF-8(BOM) 으로 저장한다. Windows PowerShell 5.1 이 BOM 없는 UTF-8 을 cp949 로 읽어 한글이 깨진다.

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Host.UI.RawUI.WindowTitle = 'AI 자료수집 · 수집 도구 설치'

$here = $PSScriptRoot
$root = Split-Path -Parent $here
$wc = Join-Path $root 'web-collecter'
$tmp = Join-Path $env:TEMP 'aiedu_collect_setup'
New-Item -ItemType Directory -Force $tmp | Out-Null

# 하위 설치(pip·bootstrap)의 한글이 기록에서 깨지지 않게 UTF-8 로 주고받는다
try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false) } catch { }
$env:PYTHONIOENCODING = 'utf-8'; $env:PYTHONUTF8 = '1'

function Say([string]$m, [string]$c = 'Gray') { Write-Host $m -ForegroundColor $c }

# 설치 기록 : 작업실 안 "설치기록" 폴더 → 쓸 수 없으면 TEMP
$stamp = '{0:yyyyMMdd_HHmmss}' -f (Get-Date)
$logFile = $null
foreach ($d in @((Join-Path $here '설치기록'), $tmp)) {
    try {
        if (-not (Test-Path -LiteralPath $d -PathType Container)) { New-Item -ItemType Directory $d -ErrorAction Stop | Out-Null }
        $f = Join-Path $d ('install_{0}.log' -f $stamp)
        [IO.File]::WriteAllText($f, '')     # 쓸 수 있는 곳인지 먼저 본다 (못 쓰면 여기서 다음 후보로)
        Start-Transcript -Path $f -Force -ErrorAction Stop | Out-Null
        Write-Host ' '
        if (Test-Path -LiteralPath $f -PathType Leaf) { $logFile = $f; break }   # 쓸 수 없는 곳이면 오류 없이 파일만 안 생긴다
        try { Stop-Transcript | Out-Null } catch { }
    } catch { }
}
# 하위 설치 출력은 Transcript 에 저절로 남지 않는다 → 한 줄씩 받아 화면과 기록에 같이 쓴다
function Invoke-Logged([string]$exe, [string[]]$argv) {
    & $exe @argv 2>&1 | ForEach-Object { Write-Host ([string]$_) }
    return $LASTEXITCODE
}
function Update-PathFromRegistry {
    $m = [Environment]::GetEnvironmentVariable('Path', 'Machine'); $u = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = (@($m, $u) | Where-Object { $_ }) -join ';'
}
function Test-Python {
    foreach ($c in @(@('py', '-3'), @('python'), @('python3'))) {
        if (-not (Get-Command $c[0] -ErrorAction SilentlyContinue)) { continue }
        $rest = @(); if ($c.Count -gt 1) { $rest = $c[1..($c.Count - 1)] }
        & $c[0] @rest -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 3)' 2>$null
        if ($LASTEXITCODE -eq 0) { return $true }
    }
    return $false
}
function Test-Node {
    if (Get-Command node -ErrorAction SilentlyContinue) { return $true }
    foreach ($n in @((Join-Path $env:LOCALAPPDATA 'Programs\nodejs\node.exe'), (Join-Path $env:ProgramFiles 'nodejs\node.exe'))) {
        if (Test-Path $n) { $env:Path = (Split-Path -Parent $n) + ';' + $env:Path; return $true }
    }
    return $false
}
$wingetOk = [bool](Get-Command winget -ErrorAction SilentlyContinue)
$result = [ordered]@{}

Say ''
Say '  수집 도구를 설치합니다. 없는 것만 차례로 설치하고, 처음 한 번 10~15분 걸립니다.' 'Cyan'
Say '  설치가 끝날 때까지 이 창을 닫지 마세요.' 'Cyan'
if ($logFile) { Say ('  설치 기록 : {0}' -f $logFile) 'DarkGray' }
else { Say '  설치 기록을 남기지 못했습니다. 막히면 이 창 화면을 사진으로 찍어 보조강사에게 보여 주세요.' 'Yellow' }
Say ''
Update-PathFromRegistry

# ---------- 1. Python ----------
Say '[1/3] Python 3.10 이상' 'White'
if (Test-Python) { Say '      이미 설치되어 있습니다' 'DarkGray'; $result['Python'] = 'ok' }
elseif ($DryRun) { Say '      [시험] winget 또는 python.org 설치 파일로 사용자 설치' 'Yellow'; $result['Python'] = 'dry' }
else {
    if ($wingetOk) {
        Say '      winget 으로 설치하는 중…'
        winget install --id Python.Python.3.12 -e --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
        Say ('      winget 종료 코드 {0}' -f $LASTEXITCODE) 'DarkGray'
        Update-PathFromRegistry
    }
    if (-not (Test-Python)) {
        Say '      python.org 공식 설치 파일로 설치하는 중…'
        try {
            $f = Join-Path $tmp 'python-3.12.10-amd64.exe'
            Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' -OutFile $f
            $p = Start-Process $f -ArgumentList '/quiet InstallAllUsers=0 PrependPath=1 Include_test=0' -Wait -PassThru
            Say ('      설치 파일 종료 코드 {0}' -f $p.ExitCode) 'DarkGray'
        } catch { Say ('      내려받지 못했습니다 : {0}' -f $_.Exception.Message) 'Red' }
        Update-PathFromRegistry
    }
    if (Test-Python) { Say '      설치했습니다' 'Green'; $result['Python'] = 'ok' }
    else { Say '      설치하지 못했습니다. https://www.python.org/downloads/windows/ 에서 직접 설치해 주세요' 'Red'; $result['Python'] = 'no' }
}

# ---------- 2. Node.js ----------
Say ''
Say '[2/3] Node.js (처음 보는 사이트를 살펴보는 agent-browser 에 필요)' 'White'
if (Test-Node) { Say '      이미 설치되어 있습니다' 'DarkGray'; $result['Node.js'] = 'ok' }
elseif ($DryRun) { Say '      [시험] winget 또는 사용자 폴더에 풀어 설치' 'Yellow'; $result['Node.js'] = 'dry' }
else {
    if ($wingetOk) {
        Say '      winget 으로 설치하는 중…'
        winget install --id OpenJS.NodeJS.LTS -e --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
        Say ('      winget 종료 코드 {0}' -f $LASTEXITCODE) 'DarkGray'
        Update-PathFromRegistry
    }
    if (-not (Test-Node)) {
        Say '      관리자 권한 없이 사용자 폴더에 설치하는 중…'
        try {
            $dest = Join-Path $env:LOCALAPPDATA 'Programs\nodejs'
            if (-not (Test-Path (Join-Path $dest 'node.exe'))) {
                $rel = Invoke-RestMethod -UseBasicParsing 'https://nodejs.org/dist/index.json' | Where-Object { $_.lts -and ($_.files -contains 'win-x64-zip') } | Select-Object -First 1
                $ver = $rel.version
                $zip = Join-Path $tmp ('node-{0}-win-x64.zip' -f $ver)
                Invoke-WebRequest -UseBasicParsing ('https://nodejs.org/dist/{0}/node-{0}-win-x64.zip' -f $ver) -OutFile $zip
                $ex = Join-Path $tmp ('node-{0}-win-x64' -f $ver)
                if (Test-Path $ex) { Remove-Item $ex -Recurse -Force }
                Expand-Archive $zip -DestinationPath $tmp -Force
                New-Item -ItemType Directory -Force (Split-Path -Parent $dest) | Out-Null
                if (Test-Path $dest) { Say ('      폴더가 이미 있어 건드리지 않았습니다 : {0}' -f $dest) 'Red' }
                else { Move-Item $ex $dest; Remove-Item $zip -Force -ErrorAction SilentlyContinue }
            }
            $u = [Environment]::GetEnvironmentVariable('Path', 'User')
            $parts = @(); if ($u) { $parts = $u -split ';' | Where-Object { $_ } }
            if ($parts -notcontains $dest) { [Environment]::SetEnvironmentVariable('Path', (($parts + $dest) -join ';'), 'User') }
        } catch { Say ('      내려받지 못했습니다 : {0}' -f $_.Exception.Message) 'Red' }
        Update-PathFromRegistry
    }
    if (Test-Node) { Say '      설치했습니다' 'Green'; $result['Node.js'] = 'ok' }
    else { Say '      설치하지 못했습니다. 당일 실습은 됩니다. https://nodejs.org/ko/download 에서 직접 설치할 수 있습니다' 'Yellow'; $result['Node.js'] = 'no' }
}

# ---------- 3. 수집 도구 ----------
Say ''
Say '[3/3] 수집 도구(web-crawler) : 수집 패키지 · 수집용 브라우저 · agent-browser' 'White'
$setup = Join-Path $wc 'scripts\setup.ps1'
if ($result['Python'] -eq 'no') { Say '      Python 이 없어 설치하지 못했습니다' 'Red'; $result['수집 도구'] = 'no' }
elseif (-not (Test-Path $setup)) { Say '      설치 스크립트가 없습니다. 처음 받은 zip 을 다시 풀어 주세요' 'Red'; $result['수집 도구'] = 'no' }
elseif ($DryRun) { Say ('      [시험] {0}' -f $setup) 'Yellow'; $result['수집 도구'] = 'dry' }
else {
    $args_ = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $setup)
    if (-not (Test-Node)) { $args_ += '-CoreOnly' }
    $code = Invoke-Logged 'powershell.exe' $args_
    if ($code -eq 0) { $result['수집 도구'] = 'ok' }
    elseif ($code -eq 1) { Say '      수집 패키지 · 브라우저는 설치됐고 agent-browser 만 끝나지 않았습니다. 당일 실습은 됩니다' 'Yellow'; $result['수집 도구'] = 'part' }
    else { Say ('      설치가 끝나지 않았습니다 (종료 코드 {0})' -f $code) 'Red'; $result['수집 도구'] = 'no' }
}

# ---------- 끝 ----------
Say ''
Say '──────── 설치 결과 ────────' 'White'
$word = @{ ok = '설치됨'; part = '일부 설치(당일 실습 가능)'; no = '설치하지 못함'; dry = '시험' }
foreach ($k in $result.Keys) {
    $c = switch ($result[$k]) { 'ok' { 'Green' } 'no' { 'Red' } default { 'Yellow' } }
    Say ('  {0,-10} {1}' -f $k, $word[$result[$k]]) $c
}
Say ''
Say '  사전 점검 창으로 돌아가 "다시 점검"을 누르세요.' 'Cyan'
if ($result.Values -contains 'no') { Say '  설치하지 못한 것이 있으면 회사 IT 담당에 설치를 요청하거나, 교육 당일 보조강사에게 알려 주세요.' 'Yellow' }
if ($logFile) { Say ('  설치 기록 : {0}' -f $logFile) 'DarkGray' }
if ($logFile) { try { Stop-Transcript | Out-Null } catch { } }
if (-not $DryRun) { [void](Read-Host '  이 창을 닫으려면 Enter') }
