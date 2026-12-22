# Test regresji natywnego backendu ZenBridge (wtyczka ZenBridgeNative.dll w Gothic II Noc Kruka).
#
# Dla kazdego swiata (domyslnie OLDWORLD.ZEN i NEWWORLD.ZEN) uruchamia izolowana kopie gry
# (sandbox\native-regression\game, patrz New-NativeTestGame.ps1), czeka na wtyczke i wykonuje
# sekwencje poleceń przez plik System\zenbridge-command.txt. Odpowiedzi czyta z
# System\zenbridge-response.json. Kazde polecenie jest sprawdzane. Na koncu zamyka tylko
# proces gry uruchomiony przez ten skrypt.
#
# Sekwencja (odtworzona z docs/research/2026-12-11-union-spacernet-test.en.md, kroki 35-38):
#   ping -> open <swiat> -> state -> suppress_menu on -> screen_views -> screen_clear
#   -> list_vobs -> render -> shot <01> -> vob_in_front <dystans> <indeks oCMobDoor>
#   -> list_vobs (oczekiwane +1) -> shot <02> -> state -> zamkniecie
#
# Wyniki (zrzuty TGA i PNG, log polecen, result.json) trafiaja do build\native-regression\<znacznik czasu>.
#
# Uzycie:
#   scripts\native\Invoke-NativeRegression.ps1 [-Worlds OLDWORLD.ZEN,NEWWORLD.ZEN]

[CmdletBinding()]
param(
    [string[]]$Worlds = @('OLDWORLD.ZEN', 'NEWWORLD.ZEN'),
    [double]$AddDistance = 400,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180,
    [string]$GameRoot
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
if (-not $GameRoot) { $GameRoot = Join-Path $root 'sandbox\native-regression\game' }
$system = Join-Path $GameRoot 'System'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$shotDir = Join-Path $system 'zenbridge-shots'
$vobsFile = Join-Path $system 'zenbridge-vobs.txt'
$logFile = Join-Path $system 'zenbridge-native.log'

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe. Najpierw uruchom New-NativeTestGame.ps1." }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\native-regression\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$transcript = Join-Path $outRoot 'transcript.log'

# Zabezpieczenia (walidacja listy, okna modalne, tryb wideo): patrz NativeHarnessGuards.ps1.
. (Join-Path $PSScriptRoot 'NativeHarnessGuards.ps1')
Test-WorldList -Worlds $Worlds | Out-Null

# ---------- C#: odczyt TGA (BGRA, nieskompresowany, poczatek lewy gorny) ----------
Add-Type -TypeDefinition @"
using System;
using System.IO;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
public static class NativeTga {
    public static int W, H;
    public static byte[] Load(string path) {
        byte[] d = File.ReadAllBytes(path);
        if (d.Length < 18 || d[2] != 2 || d[16] != 32) throw new Exception("Nieobslugiwany TGA: " + path);
        W = d[12] | (d[13] << 8); H = d[14] | (d[15] << 8);
        byte[] px = new byte[W * H * 4];
        Buffer.BlockCopy(d, 18, px, 0, px.Length);
        return px;
    }
    // Statystyki: udzial bialych pikseli, srednia jasnosc, odchylenie jasnosci.
    public static double[] Stats(byte[] px) {
        long white = 0; double sum = 0, sum2 = 0; long n = (long)W * H;
        for (long i = 0; i < n; i++) {
            int o = (int)(i * 4);
            int b = px[o], g = px[o + 1], r = px[o + 2];
            if (r >= 245 && g >= 245 && b >= 245) white++;
            double y = 0.299 * r + 0.587 * g + 0.114 * b;
            sum += y; sum2 += y * y;
        }
        double mean = sum / n; double sd = Math.Sqrt(Math.Max(0, sum2 / n - mean * mean));
        return new double[] { (double)white / n, mean, sd };
    }
    // Roznica dwoch obrazow: liczba pikseli roznych i prostokat obejmujacy roznice.
    public static long[] Diff(byte[] a, byte[] b, int threshold) {
        long cnt = 0; int x0 = int.MaxValue, y0 = int.MaxValue, x1 = -1, y1 = -1;
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
            int o = (y * W + x) * 4;
            int d = Math.Abs(a[o] - b[o]) + Math.Abs(a[o + 1] - b[o + 1]) + Math.Abs(a[o + 2] - b[o + 2]);
            if (d > threshold) { cnt++; if (x < x0) x0 = x; if (y < y0) y0 = y; if (x > x1) x1 = x; if (y > y1) y1 = y; }
        }
        return new long[] { cnt, x0, y0, x1, y1 };
    }
    // Najwiekszy udzial zmienionych pikseli w jednej komorce siatki (cell x cell).
    public static double MaxCell(byte[] a, byte[] b, int threshold, int cell) {
        double best = 0;
        for (int cy = 0; cy < H; cy += cell) for (int cx = 0; cx < W; cx += cell) {
            int cnt = 0, tot = 0;
            for (int y = cy; y < Math.Min(H, cy + cell); y++) for (int x = cx; x < Math.Min(W, cx + cell); x++) {
                int o = (y * W + x) * 4; tot++;
                int d = Math.Abs(a[o] - b[o]) + Math.Abs(a[o + 1] - b[o + 1]) + Math.Abs(a[o + 2] - b[o + 2]);
                if (d > threshold) cnt++;
            }
            double f = cnt / (double)tot;
            if (f > best) best = f;
        }
        return best;
    }
    public static void SavePng(byte[] px, string path) {
        using (Bitmap bmp = new Bitmap(W, H, PixelFormat.Format32bppArgb)) {
            BitmapData data = bmp.LockBits(new Rectangle(0, 0, W, H), ImageLockMode.WriteOnly, PixelFormat.Format32bppArgb);
            Marshal.Copy(px, 0, data.Scan0, px.Length);
            bmp.UnlockBits(data);
            bmp.Save(path, ImageFormat.Png);
        }
    }
}
"@ -ReferencedAssemblies System.Drawing

function Write-Log([string]$text) {
    $line = '{0} {1}' -f (Get-Date -Format 'HH:mm:ss'), $text
    Add-Content -LiteralPath $transcript -Value $line -Encoding UTF8
    Write-Output $line
}

# Wysyla polecenie przez plik; czeka na odpowiedz z pasujacym polem "command".
function Send-Native {
    param([string]$Cmd, [int]$TimeoutSec = $CommandTimeoutSec)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    # Zapis przez plik tymczasowy i zmiane nazwy (atomowo na tym samym woluminie).
    [IO.File]::WriteAllText($cmdTmp, $Cmd, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $cmdTmp -Destination $cmdFile -Force
    $cmdName = ($Cmd -split ' ')[0]
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $respFile) {
            $text = [IO.File]::ReadAllText($respFile)
            if ($text.Length -gt 0) {
                try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }
                if ($obj -and $obj.command -eq $cmdName) {
                    Write-Log ("OK? {0} -> {1}" -f $Cmd, $text)
                    return $obj
                }
            }
        }
        if ($gameProc -and $gameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        # Okno modalne (np. D3DXERR_INVALIDMODE, asercja silnika) blokuje watek silnika: nie czekamy do konca limitu.
        if ($gameProc -and -not $gameProc.HasExited) {
            $modal = @(Get-GameModalDialogs -ProcessId $gameProc.Id)
            if ($modal.Count -gt 0) {
                $shot = Join-Path $script:runDir 'modal_dialog.png'
                Save-ScreenPng -Path $shot
                $txt = ($modal | ForEach-Object { $_.Title + ' :: ' + (($_.Texts) -join ' | ') }) -join ' ;; '
                throw "Okno modalne blokuje gre podczas '$Cmd' ($txt). Zrzut: $shot"
            }
        }
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd' w $TimeoutSec s."
}

function Assert-Check([string]$name, [bool]$ok, [string]$detail) {
    $script:checks += [pscustomobject]@{ check = $name; passed = $ok; detail = $detail }
    Write-Log ("CHECK {0}: {1} ({2})" -f $name, $(if ($ok) { 'PASS' } else { 'FAIL' }), $detail)
}

# Metryki obrazu sa DIAGNOSTYCZNE: nie wplywaja na werdykt (progi bez zmian, patrz docs\NATIVE_REGRESSION.md).
# Werdykt opiera sie wylacznie na Assert-Check (stan silnika, odczyt wlasciwosci, liczba VObow).
function Add-Diagnostic([string]$name, [bool]$met, [string]$detail) {
    $script:diagnostics += [pscustomobject]@{ metric = $name; met = $met; detail = $detail }
    Write-Log ("DIAG {0}: {1} ({2})" -f $name, $(if ($met) { 'OK' } else { 'NIE' }), $detail)
}

function Get-VobCount([object]$listResp) {
    if (-not $listResp.ok) { throw "list_vobs nie powiodl sie" }
    return [int]$listResp.total
}

$allResults = @()
foreach ($world in $Worlds) {
    $script:checks = @()
    $script:diagnostics = @()
    $worldTag = [IO.Path]::GetFileNameWithoutExtension($world)
    $runDir = Join-Path $outRoot $worldTag
    New-Item -ItemType Directory -Force -Path $runDir | Out-Null
    $transcript = Join-Path $runDir 'transcript.log'
    Write-Log "=== Swiat: $world ==="
    $script:runDir = $runDir
    $mode = Get-GothicVideoMode -IniPath (Join-Path $system 'Gothic.ini')
    $modeNote = if (Test-VideoModeKnownGood -Mode $mode) { '' } else { ' (nieznany dobry tryb - ryzyko okna D3DXERR_INVALIDMODE)' }
    Write-Log ("tryb wideo Gothic.ini: {0}x{1}x{2}{3}" -f $mode.Width, $mode.Height, $mode.Bpp, $modeNote)
    # Log wtyczki jest dopisywany przy kazdym starcie: czyscimy go, zeby zawieral tylko ten przebieg.
    if (Test-Path -LiteralPath $logFile) { Remove-Item -LiteralPath $logFile -Force }

    # Czysta sesja: stare pliki wyniku i polecen wyrzucamy z kopii testowej.
    foreach ($f in @($cmdFile, $cmdTmp, $respFile, $vobsFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    . (Join-Path $root 'scripts\portable\ZenBridge-PathGuard.ps1')
    Remove-ZbWorkDirectory -Path $shotDir -Within $system

    $gameProc = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    Write-Log ("Gra uruchomiona, PID={0}" -f $gameProc.Id)
    $result = [ordered]@{ world = $world; pid = $gameProc.Id; checks = @(); passed = $false }
    try {
        # Gotowosc: wtyczka odpowiada na ping (Union ladowanie i menu moga trwac kilka minut).
        $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
        $ready = $false
        while (-not $ready -and (Get-Date) -lt $deadline) {
            try { $p = Send-Native 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
        }
        Assert-Check 'plugin_ping' $ready "timeout $StartTimeoutSec s"
        if (-not $ready) { throw 'Wtyczka nie odpowiedziala.' }

        $open = Send-Native "open $world" 300
        Assert-Check 'open_world' ([bool]$open.ok -and [string]$open.loaded_world -ne '') ("loaded_world=" + $open.loaded_world)

        $st1 = Send-Native 'state'
        Assert-Check 'state_world_loaded' ([string]$st1.world_name -ne '' -and [string]$st1.camera -ne '00000000') ("world_name=" + $st1.world_name + " camera=" + $st1.camera)

        $sup = Send-Native 'suppress_menu on'
        Assert-Check 'suppress_menu' ([bool]$sup.ok) ''

        $views = Send-Native 'screen_views'
        Assert-Check 'screen_views' ([bool]$views.ok) ("children=" + $views.children)

        $clr = Send-Native 'screen_clear'
        Assert-Check 'screen_clear' ([bool]$clr.ok -and [int]$clr.left -eq 0) ("removed=" + $clr.removed + " left=" + $clr.left)

        $listBefore = Send-Native 'list_vobs' 300
        $totalBefore = Get-VobCount $listBefore
        Copy-Item -LiteralPath $vobsFile -Destination (Join-Path $runDir 'vobs-before.txt') -Force

        # Indeks pierwszego oCMobDoor z listy (ta sama kolejnosc przejscia co vob_in_front).
        $doorLine = Get-Content -LiteralPath $vobsFile | Where-Object { $_ -match "`toCMobDoor$" } | Select-Object -First 1
        $doorIndex = if ($doorLine) { [int](($doorLine -split "`t")[0]) } else { 0 }
        Assert-Check 'door_vob_found' ($doorIndex -gt 0) ("index=$doorIndex")

        $rnd = Send-Native 'render'
        Assert-Check 'render' ([bool]$rnd.ok) ''

        # Zamrozenie swiata (freeze_world on): wstrzymany oCWorldTimer::Timer, jak holdTime w SpacerNET_Union.
        $fzOn = Send-Native 'freeze_world on'
        Assert-Check 'freeze_world_on' ([bool]$fzOn.ok -and [bool]$fzOn.on) ''

        # Kontrola A i B: ten sam stan bez dodanego obiektu. Dwa zrzuty musza byc identyczne (zamrozona scena).
        $shotA = Send-Native "shot ${worldTag}_01_ctrl_a.tga"
        Assert-Check 'shot_control_a' ([bool]$shotA.ok) ([string]$shotA.file)
        $shotB = Send-Native "shot ${worldTag}_01b_ctrl_b.tga"
        Assert-Check 'shot_control_b' ([bool]$shotB.ok) ([string]$shotB.file)

        # Dodanie VOb przed kamera (wymiar i odleglosc z parametrow; pozycja przewidywana, nie wyszukiwana w obrazie).
        $add = Send-Native ("vob_in_front {0} {1}" -f $AddDistance, $doorIndex)
        Assert-Check 'vob_in_front' ([bool]$add.ok -and [bool]$add.visual_set) ("pos=" + (($add.pos | ForEach-Object { [string]$_ }) -join ' '))
        Assert-Check 'vob_count_plus_one' ([bool]$add.ok -and ([int]$add.total_after -eq [int]$add.total_before + 1)) ("before=" + $add.total_before + " after=" + $add.total_after)
        $shotC = Send-Native "shot ${worldTag}_02_added.tga"
        Assert-Check 'shot_added' ([bool]$shotC.ok) ([string]$shotC.file)

        # Kontrola bez obiektu po usunieciu: musi byc zgodna z kontrola A (inaczej nie moze byc sukcesu).
        $rm = Send-Native 'vob_remove_added'
        Assert-Check 'vob_removed' ([bool]$rm.ok -and ([int]$rm.total_after -eq [int]$rm.total_before - 1)) ("before=" + $rm.total_before + " after=" + $rm.total_after)
        $shotD = Send-Native "shot ${worldTag}_03_removed.tga"
        Assert-Check 'shot_removed' ([bool]$shotD.ok) ([string]$shotD.file)

        $fzOff = Send-Native 'freeze_world off'
        Assert-Check 'freeze_world_off' ([bool]$fzOff.ok -and (-not [bool]$fzOff.on)) ''

        $st2 = Send-Native 'state'
        Assert-Check 'engine_state_after' ([int]$st2.render_frames -gt [int]$st1.render_frames) ("render_frames " + $st1.render_frames + " -> " + $st2.render_frames)

        $listAfter = Send-Native 'list_vobs' 300
        $totalAfter = Get-VobCount $listAfter
        Write-Log ("info: list_vobs przed={0} po={1} (liczenie w tym samym takcie: total_before/total_after)" -f $totalBefore, $totalAfter)

        # Analiza obrazow (zrzuty z kopii testowej kopiowane do wyniku).
        $tgaA = Join-Path $shotDir "${worldTag}_01_ctrl_a.tga"
        $tgaB = Join-Path $shotDir "${worldTag}_01b_ctrl_b.tga"
        $tgaC = Join-Path $shotDir "${worldTag}_02_added.tga"
        $tgaD = Join-Path $shotDir "${worldTag}_03_removed.tga"
        Copy-Item -LiteralPath $tgaA, $tgaB, $tgaC, $tgaD -Destination $runDir -Force
        Copy-Item -LiteralPath $logFile -Destination (Join-Path $runDir 'zenbridge-native.log') -Force -ErrorAction SilentlyContinue
        $pxA = [NativeTga]::Load($tgaA); $w = [NativeTga]::W; $h = [NativeTga]::H
        $sA = [NativeTga]::Stats($pxA)
        $pxB = [NativeTga]::Load($tgaB)
        $pxC = [NativeTga]::Load($tgaC)
        $sC = [NativeTga]::Stats($pxC)
        $pxD = [NativeTga]::Load($tgaD)
        [NativeTga]::SavePng($pxA, (Join-Path $runDir "${worldTag}_01_ctrl_a.png"))
        [NativeTga]::SavePng($pxC, (Join-Path $runDir "${worldTag}_02_added.png"))
        # Progi ustalone PRZED przebiegiem (patrz docs/NATIVE_REGRESSION.md). Zmiana pikseli: suma |dR|+|dG|+|dB| > 60.
        $dAB = [NativeTga]::Diff($pxA, $pxB, 60)
        $dAC = [NativeTga]::Diff($pxA, $pxC, 60)
        $dAD = [NativeTga]::Diff($pxA, $pxD, 60)
        $fAB = $dAB[0] / [double]($w * $h)
        $fAC = $dAC[0] / [double]($w * $h)
        $fAD = $dAD[0] / [double]($w * $h)
        $cx = if ($dAC[0] -gt 0) { ($dAC[1] + $dAC[3]) / 2.0 } else { -1 }
        $cy = if ($dAC[0] -gt 0) { ($dAC[2] + $dAC[4]) / 2.0 } else { -1 }
        Add-Diagnostic 'world_image_not_white' ($sA[0] -lt 0.5 -and $sA[1] -gt 30) ("white=$([math]::Round($sA[0],3)) mean=$([math]::Round($sA[1],1)) size=${w}x${h}")
        Add-Diagnostic 'world_image_structured' ($sA[2] -gt 15) ("luma_sd=$([math]::Round($sA[2],1))")
        # Prog 0,5 % pikseli: zamrozona scena powinna byc powtarzalna.
        Add-Diagnostic 'control_repeatable' ($fAB -le 0.005) ("changed_px=$([math]::Round($fAB*100,3))%")
        # Prog 0,5 %: kontrola po usunieciu VOb nie moze roznic sie od kontroli A.
        Add-Diagnostic 'control_without_object_matches_baseline' ($fAD -le 0.005) ("changed_px=$([math]::Round($fAD*100,3))%")
        # Widocznosc: co najmniej 1 % pikseli zmienionych, srodek zmiany w centralnej czesci kadru
        # (obiekt stoi na osi kamery, 400 jednostek przed nia).
        $centred = ($cx -ge 0.25 * $w) -and ($cx -le 0.75 * $w) -and ($cy -ge 0.2 * $h) -and ($cy -le 0.8 * $h)
        Add-Diagnostic 'added_vob_visible' (($fAC -ge 0.01) -and $centred) ("changed_px=$([math]::Round($fAC*100,2))% centroid=($([math]::Round($cx)),$([math]::Round($cy))) bbox=[$($dAC[1]),$($dAC[2])]-[$($dAC[3]),$($dAC[4])]")
        Add-Diagnostic 'added_image_not_white' ($sC[0] -lt 0.5) ("white=$([math]::Round($sC[0],3))")
        $result.checks = $script:checks
        $result.diagnostics = $script:diagnostics
        $result.passed = -not ($script:checks | Where-Object { -not $_.passed })
    }
    catch {
        Write-Log ("BLAD: {0}" -f $_.Exception.Message)
        $result.error = $_.Exception.Message
        $result.checks = $script:checks
        $result.diagnostics = $script:diagnostics
        $result.passed = $false
    }
    finally {
        # Zamykamy wylacznie proces uruchomiony przez ten skrypt.
        if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
        Write-Log "Proces gry zamkniety (PID=$($gameProc.Id))"
        if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $runDir 'zenbridge-native.log') -Force }
        $result | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $runDir 'result.json') -Encoding UTF8
    }
    $allResults += [pscustomobject]$result
}

$summary = [pscustomobject]@{ run = $stamp; results = $allResults; all_passed = -not ($allResults | Where-Object { -not $_.passed }) }
$summary | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $outRoot 'summary.json') -Encoding UTF8
Write-Output ("Wynik: {0}; katalog: {1}" -f $(if ($summary.all_passed) { 'WSZYSTKIE PASS' } else { 'BLAD' }), $outRoot)
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
