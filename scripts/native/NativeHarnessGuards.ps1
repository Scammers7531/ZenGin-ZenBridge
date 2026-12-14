# Zabezpieczenia procedury regresji natywnej (dolaczane przez Invoke-NativeRegression.ps1
# i Test-NativeHarnessGuards.ps1). Wszystkie funkcje sa czysto diagnostyczne albo walidujace.

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
if (-not ('ZbWin.Native' -as [type])) { Add-Type -Namespace ZbWin -Name Native -MemberDefinition @'
public delegate bool EnumWindowsProc(System.IntPtr h, System.IntPtr lp);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc cb, System.IntPtr lp);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool EnumChildWindows(System.IntPtr parent, EnumWindowsProc cb, System.IntPtr lp);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(System.IntPtr h, out uint pid);
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet=System.Runtime.InteropServices.CharSet.Auto)] public static extern int GetClassName(System.IntPtr h, System.Text.StringBuilder s, int n);
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet=System.Runtime.InteropServices.CharSet.Auto)] public static extern int GetWindowText(System.IntPtr h, System.Text.StringBuilder s, int n);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool IsWindowVisible(System.IntPtr h);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool PostMessage(System.IntPtr h, uint msg, System.IntPtr w, System.IntPtr l);
'@ }

# Lista swiatow: jeden swiat na wywolanie. Przekazanie "A.ZEN,B.ZEN" w -File daje jedna nazwe
# z przecinkiem (blad z 2026-12-13), wiec jest odrzucane przed uruchomieniem gry.
function Test-WorldList {
    param([string[]]$Worlds)
    foreach ($w in $Worlds) {
        if ($w -match '[,;\s]') { throw "Nieprawidlowa nazwa swiata '$w': podaj jeden swiat na wywolanie (bez przecinkow i spacji)." }
        if ($w -notmatch '\.ZEN$') { throw "Nazwa swiata '$w' musi konczyc sie na .ZEN." }
    }
    return $true
}

# Odczyt trybu pelnoekranowego z Gothic.ini (sekcja [VIDEO]).
function Get-GothicVideoMode {
    param([string]$IniPath)
    $text = [IO.File]::ReadAllText($IniPath, [Text.Encoding]::GetEncoding(28591))
    $x = [regex]::Match($text, '(?m)^zVidResFullscreenX=(\d+)').Groups[1].Value
    $y = [regex]::Match($text, '(?m)^zVidResFullscreenY=(\d+)').Groups[1].Value
    $b = [regex]::Match($text, '(?m)^zVidResFullscreenBPP=(\d+)').Groups[1].Value
    return [pscustomobject]@{ Width = [int]$x; Height = [int]$y; Bpp = [int]$b }
}

# Tryb 1680x1050 (zapisany w Gothic.ini kopii) powodowal D3DXERR_INVALIDMODE przy ladowaniu swiata
# (2026-12-13, okno "X: XD3D_InitPerDX"); udany przebieg z 12.12 uzywal 1600x900.
# Lista znanych dobrych trybow: tylko ostrzezenie, nie blokada.
$script:KnownGoodVideoModes = @('1600x900')

function Test-VideoModeKnownGood {
    param([pscustomobject]$Mode)
    return ($script:KnownGoodVideoModes -contains ('{0}x{1}' -f $Mode.Width, $Mode.Height))
}

# Okna dialogowe (#32770) widoczne w procesie gry, z tekstem statycznym. Pusta lista = brak blokady.
function Get-GameModalDialogs {
    param([int]$ProcessId)
    $found = New-Object System.Collections.ArrayList
    $cb = [ZbWin.Native+EnumWindowsProc]{ param($h, $lp)
        $p = [uint32]0; [void][ZbWin.Native]::GetWindowThreadProcessId($h, [ref]$p)
        $c = New-Object System.Text.StringBuilder 256; [void][ZbWin.Native]::GetClassName($h, $c, 256)
        if ([int]$p -eq $ProcessId -and $c.ToString() -eq '#32770' -and [ZbWin.Native]::IsWindowVisible($h)) {
            $t = New-Object System.Text.StringBuilder 512; [void][ZbWin.Native]::GetWindowText($h, $t, 512)
            $texts = New-Object System.Collections.ArrayList
            $ccb = [ZbWin.Native+EnumWindowsProc]{ param($ch, $cl)
                $s = New-Object System.Text.StringBuilder 512; [void][ZbWin.Native]::GetWindowText($ch, $s, 512)
                if ($s.Length -gt 0) { [void]$texts.Add($s.ToString()) }
                $true }
            [void][ZbWin.Native]::EnumChildWindows($h, $ccb, [IntPtr]::Zero)
            [void]$found.Add([pscustomobject]@{ Handle = $h; Title = $t.ToString(); Texts = @($texts) })
        }
        $true }
    [void][ZbWin.Native]::EnumWindows($cb, [IntPtr]::Zero)
    return @($found)
}

# Zamkniecie okien modalnych gry zamiast przerywania testu (etap 1: zawieszanie automatyzacji).
# Wysyla WM_CLOSE (0x0010) do kazdego widocznego okna #32770 procesu gry, zapisuje tytul i teksty
# do build\native-dialogs.log i zwraca liczbe zamknietych okien. Test dalej czeka na odpowiedz
# z limitem czasu z wywolujacego skryptu, wiec powtarzajace sie okno konczy sie bledem, a nie zawieszeniem.
function Close-GameModalDialogs {
    param([int]$ProcessId, [string]$Context = '')
    $dialogs = @(Get-GameModalDialogs -ProcessId $ProcessId)
    if ($dialogs.Count -eq 0) { return 0 }
    $logPath = Join-Path $PSScriptRoot '..\..\build\native-dialogs.log'
    New-Item -ItemType Directory -Force -Path (Split-Path $logPath) | Out-Null
    foreach ($d in $dialogs) {
        [ZbWin.Native]::PostMessage($d.Handle, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
        $line = '{0} | pid={1} | context={2} | title={3} | texts={4}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $ProcessId, $Context, $d.Title, (($d.Texts) -join ' / ')
        Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8
    }
    Start-Sleep -Milliseconds 400
    return $dialogs.Count
}

# Zrzut calego ekranu do pliku PNG (diagnostyka okna blokady).
function Save-ScreenPng {
    param([string]$Path)
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen(0, 0, 0, 0, $bmp.Size)
    $bmp.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
}
