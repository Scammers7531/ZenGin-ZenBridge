<#
.SYNOPSIS
  Prototyp badawczy: test round-trip świata ZEN przez ZenKit z niezależną weryfikacją (bsdump).
.DESCRIPTION
  Dla każdego świata: zkprobe roundtrip (odczyt -> zapis do NOWEGO pliku -> odczyt -> porównanie modeli),
  następnie bsdump oryginału i wyniku oraz histogram różnic wpisów. Wejście nigdy nie jest nadpisywane;
  przed i po teście sprawdzana jest suma SHA-256 wejścia. Drugi przebieg (wynik -> wynik2) sprawdza idempotencję.
  Wyniki: <Out>/*.zen (sandbox), <Report>/*.txt (logs). Nie publikować - zawiera dane gry.
.EXAMPLE
  pwsh -File research/zenkit-probe/run-roundtrip.ps1 -World sandbox/worlds/.../OLDWORLD.ZEN -Name NK_OLDWORLD
#>
param(
    [Parameter(Mandatory)][string]$World,
    [Parameter(Mandatory)][string]$Name,
    [string]$Bin = 'build/research/zenkit-probe-x64',
    [string]$Out = 'sandbox/worlds/roundtrip',
    [string]$Report = 'logs/zenkit-probe',
    [ValidateSet('binsafe', 'ascii', 'binary')][string]$Format = 'binsafe'
)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force $Out, $Report, 'build/research/dumps' | Out-Null
# ZenKit zapisuje nazwę użytkownika systemu w nagłówku archiwum - podmieniamy ją na neutralną.
$env:USERNAME = 'zenbridge-research'; $env:USER = 'zenbridge-research'

$inHash = (Get-FileHash $World).Hash
$o1 = Join-Path $Out "$Name.zenkit-$Format.zen"
$o2 = Join-Path $Out "$Name.zenkit-$Format.pass2.zen"
$r = Join-Path $Report "roundtrip-$Name-$Format.txt"

& "$Bin/zkprobe.exe" roundtrip $World $o1 $Format *> $r
$rc1 = $LASTEXITCODE
& "$Bin/zkprobe.exe" roundtrip $o1 $o2 $Format *> (Join-Path $Report "roundtrip-$Name-$Format-pass2.txt")
$rc2 = $LASTEXITCODE

$summary = [ordered]@{
    world = $World; input_sha256 = $inHash; input_unchanged = ((Get-FileHash $World).Hash -eq $inHash)
    zkprobe_pass1_exit = $rc1; zkprobe_pass2_exit = $rc2
    output_bytes = (Get-Item $o1).Length; input_bytes = (Get-Item $World).Length
}

if ($Format -eq 'binsafe') {
    $dA = "build/research/dumps/$Name.orig.txt"; $dB = "build/research/dumps/$Name.zk.txt"; $dC = "build/research/dumps/$Name.zk2.txt"
    & "$Bin/bsdump.exe" $World --no-index > $dA
    & "$Bin/bsdump.exe" $o1 --no-index > $dB
    & "$Bin/bsdump.exe" $o2 --no-index > $dC
    $a = [IO.File]::ReadAllLines((Resolve-Path $dA)); $b = [IO.File]::ReadAllLines((Resolve-Path $dB)); $c = [IO.File]::ReadAllLines((Resolve-Path $dC))
    $h = @{}
    $n = [Math]::Min($a.Count, $b.Count)
    for ($i = 0; $i -lt $n; $i++) {
        if ($a[$i] -ne $b[$i]) {
            $ka = ($a[$i].Trim() -replace '=.*$', '' -replace 'childs\d+', 'childsN' -replace '^\[(\S+) (\S+) (\d+)\]$', '[$1 $2 v]')
            $kb = ($b[$i].Trim() -replace '=.*$', '' -replace 'childs\d+', 'childsN' -replace '^\[(\S+) (\S+) (\d+)\]$', '[$1 $2 v]')
            $k = if ($ka -eq $kb) { $ka } else { "$ka <> $kb" }
            $h[$k]++
        }
    }
    $summary.dump_lines_original = $a.Count
    $summary.dump_lines_zenkit = $b.Count
    $summary.differing_lines = ($h.Values | Measure-Object -Sum).Sum
    $summary.pass2_identical_to_pass1_dump = (Compare-Object $b $c -SyncWindow 0 | Measure-Object).Count -eq 0
    $summary.diff_by_key = [ordered]@{}
    foreach ($e in ($h.GetEnumerator() | Sort-Object Value -Descending)) { $summary.diff_by_key[$e.Name] = $e.Value }
}
$summary | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 (Join-Path $Report "roundtrip-$Name-$Format.summary.json")
$summary | ConvertTo-Json -Depth 4
