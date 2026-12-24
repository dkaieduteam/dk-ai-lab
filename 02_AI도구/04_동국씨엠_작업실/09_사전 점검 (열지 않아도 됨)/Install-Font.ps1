[CmdletBinding()]
param(
    [switch]$DryRun     # 설치하지 않고 할 일만 보여 준다 (확인용)
)
# 본고딕 글꼴 설치 창 — 사전 점검 창 본고딕 줄의 "글꼴 설치"가 Install-Font.cmd 로 연다.
# 동국씨엠 주니어사원 과정 사본 : 글꼴 자리만 바꿨다. zip 안 skill 복사본 .claude\skills\dkgroup-ppt-2026\assets\fonts 의
# 본고딕 3종(Normal · Medium · Bold, Adobe Source Han Sans K 2.005R · SIL OFL, LICENSE.txt 함께)을
# 관리자 권한 없이 현재 사용자 글꼴로 설치한다. 이미 있는 굵기는 건너뛴다. 인터넷은 쓰지 않는다.
# 설치 방식 = dkgroup-ppt-2026 skill 의 scripts/install_fonts.py 와 같다 (사용자 글꼴 폴더 복사 + HKCU 등록).
# 이 파일은 UTF-8(BOM) 으로 저장한다. Windows PowerShell 5.1 이 BOM 없는 UTF-8 을 cp949 로 읽어 한글이 깨진다.

$ErrorActionPreference = 'Continue'
$Host.UI.RawUI.WindowTitle = '동국씨엠 AI 활용교육 · 본고딕 글꼴 설치'
function Say([string]$m, [string]$c = 'Gray') { Write-Host $m -ForegroundColor $c }

$src = Join-Path (Split-Path -Parent $PSScriptRoot) '.claude\skills\dkgroup-ppt-2026\assets\fonts'
$dst = Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Fonts'
$regPath = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts'
$weights = @('Medium', 'Bold', 'Normal')

Add-Type -Namespace AiEdu -Name Gdi -MemberDefinition @'
[DllImport("gdi32.dll", CharSet = CharSet.Unicode)] public static extern int AddFontResourceW(string f);
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern System.IntPtr SendMessageTimeoutW(System.IntPtr h, uint m, System.UIntPtr w, System.IntPtr l, uint f, uint t, out System.UIntPtr r);
'@

# 이미 설치된 굵기 : 사용자 · PC 글꼴 등록부에 이름(본고딕 · Source Han Sans K)과 굵기가 함께 있는 것
$names = @()
foreach ($k in @('HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts', $regPath)) {
    try { $names += (Get-Item -LiteralPath $k -ErrorAction Stop).Property } catch { }
}
function Test-Weight([string]$w) {
    foreach ($n in $names) {
        if (($n -like '*본고딕*' -or $n -like '*Source Han Sans K*' -or $n -like '*SourceHanSansK*') -and $n -like "*$w*") { return $true }
    }
    return $false
}

Say ''
Say '  본고딕 글꼴(동국씨엠 양식 글꼴)을 설치합니다. 관리자 권한은 필요 없습니다.' 'Cyan'
Say ''
$ok = 0; $bad = 0
foreach ($w in $weights) {
    $file = "SourceHanSansK-$w.otf"
    if (Test-Weight $w) { Say ("  본고딕 {0,-7} 이미 설치되어 있습니다" -f $w) 'DarkGray'; $ok++; continue }
    $from = Join-Path $src $file
    if (-not (Test-Path -LiteralPath $from -PathType Leaf)) {
        Say ("  본고딕 {0,-7} 글꼴 파일이 없습니다 : assets\fonts\{1}" -f $w, $file) 'Red'; $bad++; continue
    }
    if ($DryRun) { Say ("  [시험] 본고딕 {0} → {1}" -f $w, $dst) 'Yellow'; continue }
    try {
        New-Item -ItemType Directory -Force $dst | Out-Null
        $to = Join-Path $dst $file
        if (-not (Test-Path -LiteralPath $to -PathType Leaf)) { Copy-Item -LiteralPath $from -Destination $to -ErrorAction Stop }
        if (-not (Test-Path -LiteralPath $regPath)) { New-Item -Path $regPath -Force | Out-Null }
        New-ItemProperty -LiteralPath $regPath -Name "Source Han Sans K $w (OpenType)" -Value $to -PropertyType String -Force -ErrorAction Stop | Out-Null
        [void][AiEdu.Gdi]::AddFontResourceW($to)
        Say ("  본고딕 {0,-7} 설치했습니다" -f $w) 'Green'; $ok++
    } catch {
        Say ("  본고딕 {0,-7} 설치하지 못했습니다 : {1}" -f $w, $_.Exception.Message) 'Red'; $bad++
    }
}
if (-not $DryRun) {
    $r = [UIntPtr]::Zero   # 열려 있는 프로그램에 글꼴 목록이 바뀌었다고 알린다 (WM_FONTCHANGE)
    try { [void][AiEdu.Gdi]::SendMessageTimeoutW([IntPtr]0xffff, 0x1D, [UIntPtr]::Zero, [IntPtr]::Zero, 2, 1000, [ref]$r) } catch { }
}

Say ''
if ($bad) {
    Say '  설치하지 못한 글꼴이 있습니다. 처음 받은 zip을 마우스 오른쪽 → 압축 풀기 로 다시 풀고 다시 누르거나,' 'Yellow'
    Say '  교육 당일 보조강사에게 알려 주세요. 글꼴이 없어도 실습은 진행됩니다.' 'Yellow'
} else {
    Say '  본고딕 3종이 모두 준비되었습니다.' 'Green'
    Say '  PowerPoint 가 열려 있으면 닫았다 다시 열어야 글꼴이 보입니다.' 'Cyan'
}
Say '  사전 점검 창으로 돌아가 "다시 점검"을 누르세요.' 'Cyan'
Say ''
if (-not $DryRun) { [void](Read-Host '  이 창을 닫으려면 Enter') }
