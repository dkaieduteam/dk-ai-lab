[CmdletBinding()]
param(
    [switch]$DryRun     # 설치하지 않고 할 일만 보여 준다 (확인용)
)
# PPT 실습 도구 설치 창 — 사전 점검 창의 "설치 시작"이 Install-Tools.cmd 로 연다.
# 없는 것만 차례로 설치한다 : Python(사용자 설치) → PPT 실습 부품(python-pptx · openpyxl, pip --user)
# 틀 = 03_AI를 활용한 자료수집 세트의 Install-Tools.ps1 (Python 설치 부분 같음)
# 이 파일은 UTF-8(BOM) 으로 저장한다. Windows PowerShell 5.1 이 BOM 없는 UTF-8 을 cp949 로 읽어 한글이 깨진다.

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Host.UI.RawUI.WindowTitle = '회사 양식 PPT · 실습 도구 설치'

$here = $PSScriptRoot
$tmp = Join-Path $env:TEMP 'aiedu_ppt_setup'
New-Item -ItemType Directory -Force $tmp | Out-Null

try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false) } catch { }
$env:PYTHONIOENCODING = 'utf-8'; $env:PYTHONUTF8 = '1'

function Say([string]$m, [string]$c = 'Gray') { Write-Host $m -ForegroundColor $c }

# 설치 기록 : 이 폴더 안 "설치기록" 폴더 → 쓸 수 없으면 TEMP
$stamp = '{0:yyyyMMdd_HHmmss}' -f (Get-Date)
$logFile = $null
foreach ($d in @((Join-Path $here '설치기록'), $tmp)) {
    try {
        if (-not (Test-Path -LiteralPath $d -PathType Container)) { New-Item -ItemType Directory $d -ErrorAction Stop | Out-Null }
        $f = Join-Path $d ('install_{0}.log' -f $stamp)
        [IO.File]::WriteAllText($f, '')
        Start-Transcript -Path $f -Force -ErrorAction Stop | Out-Null
        Write-Host ' '
        if (Test-Path -LiteralPath $f -PathType Leaf) { $logFile = $f; break }
        try { Stop-Transcript | Out-Null } catch { }
    } catch { }
}
function Update-PathFromRegistry {
    $m = [Environment]::GetEnvironmentVariable('Path', 'Machine'); $u = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = (@($m, $u) | Where-Object { $_ }) -join ';'
}
# Python 3.10 이상을 찾아 실행 명령(배열)을 돌려준다. 없으면 $null
function Find-Python {
    $cands = @(@('py', '-3'), @('python'), @('python3'))
    $cands += @(Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python3*\python.exe') -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { , @($_.FullName) })
    foreach ($c in $cands) {
        if (-not (Get-Command $c[0] -ErrorAction SilentlyContinue)) { continue }
        $rest = @(); if ($c.Count -gt 1) { $rest = $c[1..($c.Count - 1)] }
        & $c[0] @rest -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 3)' 2>$null
        if ($LASTEXITCODE -eq 0) { return , $c }
    }
    return $null
}
function Invoke-Py($c, [string[]]$argv) {
    $rest = @(); if ($c.Count -gt 1) { $rest = $c[1..($c.Count - 1)] }
    & $c[0] @rest @argv 2>&1 | ForEach-Object { Write-Host ([string]$_) }
    return $LASTEXITCODE
}
$wingetOk = [bool](Get-Command winget -ErrorAction SilentlyContinue)
$result = [ordered]@{}

Say ''
Say '  PPT 실습 도구를 설치합니다. 없는 것만 차례로 설치하고, 처음 한 번 3~5분 걸립니다.' 'Cyan'
Say '  설치가 끝날 때까지 이 창을 닫지 마세요.' 'Cyan'
if ($logFile) { Say ('  설치 기록 : {0}' -f $logFile) 'DarkGray' }
else { Say '  설치 기록을 남기지 못했습니다. 막히면 이 창 화면을 사진으로 찍어 보조강사에게 보여 주세요.' 'Yellow' }
Say ''
Update-PathFromRegistry

# ---------- 1. Python ----------
Say '[1/2] Python 3.10 이상' 'White'
$py = Find-Python
if ($py) { Say '      이미 설치되어 있습니다' 'DarkGray'; $result['Python'] = 'ok' }
elseif ($DryRun) { Say '      [시험] winget 또는 python.org 설치 파일로 사용자 설치' 'Yellow'; $result['Python'] = 'dry' }
else {
    if ($wingetOk) {
        Say '      winget 으로 설치하는 중…'
        winget install --id Python.Python.3.12 -e --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
        Say ('      winget 종료 코드 {0}' -f $LASTEXITCODE) 'DarkGray'
        Update-PathFromRegistry
        $py = Find-Python
    }
    if (-not $py) {
        Say '      python.org 공식 설치 파일로 설치하는 중…'
        try {
            $f = Join-Path $tmp 'python-3.12.10-amd64.exe'
            Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' -OutFile $f
            $p = Start-Process $f -ArgumentList '/quiet InstallAllUsers=0 PrependPath=1 Include_test=0' -Wait -PassThru
            Say ('      설치 파일 종료 코드 {0}' -f $p.ExitCode) 'DarkGray'
        } catch { Say ('      내려받지 못했습니다 : {0}' -f $_.Exception.Message) 'Red' }
        Update-PathFromRegistry
        $py = Find-Python
    }
    if ($py) { Say '      설치했습니다' 'Green'; $result['Python'] = 'ok' }
    else { Say '      설치하지 못했습니다. https://www.python.org/downloads/windows/ 에서 직접 설치해 주세요 (첫 화면의 "Add python.exe to PATH" 체크)' 'Red'; $result['Python'] = 'no' }
}

# ---------- 2. PPT 실습 부품 ----------
Say ''
Say '[2/2] PPT 실습 부품 (python-pptx · openpyxl : AI가 PPT 파일을 만들 때 씀)' 'White'
if (-not $py) {
    if ($DryRun) { Say '      [시험] pip install --user python-pptx openpyxl' 'Yellow'; $result['PPT 실습 부품'] = 'dry' }
    else { Say '      Python 이 없어 설치하지 못했습니다' 'Red'; $result['PPT 실습 부품'] = 'no' }
}
elseif ((Invoke-Py $py @('-c', 'import pptx, openpyxl')) -eq 0) { Say '      이미 설치되어 있습니다' 'DarkGray'; $result['PPT 실습 부품'] = 'ok' }
elseif ($DryRun) { Say '      [시험] pip install --user python-pptx openpyxl' 'Yellow'; $result['PPT 실습 부품'] = 'dry' }
else {
    Say '      설치하는 중… (1~2분)'
    $null = Invoke-Py $py @('-m', 'pip', 'install', '--user', '--disable-pip-version-check', 'python-pptx', 'openpyxl')
    if ((Invoke-Py $py @('-c', 'import pptx, openpyxl')) -eq 0) { Say '      설치했습니다' 'Green'; $result['PPT 실습 부품'] = 'ok' }
    else { Say '      설치하지 못했습니다 (사내망에서 pypi.org 가 막혔을 수 있습니다)' 'Red'; $result['PPT 실습 부품'] = 'no' }
}

# ---------- 끝 ----------
Say ''
Say '──────── 설치 결과 ────────' 'White'
$word = @{ ok = '설치됨'; no = '설치하지 못함'; dry = '시험' }
foreach ($k in $result.Keys) {
    $c = switch ($result[$k]) { 'ok' { 'Green' } 'no' { 'Red' } default { 'Yellow' } }
    Say ('  {0,-14} {1}' -f $k, $word[$result[$k]]) $c
}
Say ''
Say '  사전 점검 창으로 돌아가 "다시 점검"을 누르세요.' 'Cyan'
if ($result.Values -contains 'no') { Say '  설치하지 못한 것이 있으면 회사 IT 담당에 설치를 요청하거나, 교육 당일 보조강사에게 알려 주세요.' 'Yellow' }
if ($logFile) { Say ('  설치 기록 : {0}' -f $logFile) 'DarkGray' }
if ($logFile) { try { Stop-Transcript | Out-Null } catch { } }
if (-not $DryRun) { [void](Read-Host '  이 창을 닫으려면 Enter') }
