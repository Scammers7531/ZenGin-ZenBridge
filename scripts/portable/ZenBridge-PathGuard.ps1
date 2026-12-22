# ZenBridge - ochrona przed skasowaniem lub nadpisaniem cudzych danych (PowerShell 5.1 lub 7). Plik dolaczany (dot-source).
#
# Zasady:
#   1. Sciezki porownujemy po rozwiazaniu przez Windows (junction, symlink, subst, nazwy 8.3, wielkosc liter), a dodatkowo po
#      identyfikatorze katalogu na dysku (numer woluminu + numer pliku). Dwie rozne nazwy tego samego katalogu sa wiec tym samym.
#   2. Nie ma tu rekurencyjnego kasowania sciezki. Kopie gry usuwamy plik po pliku i tylko pliki zgodne z manifestem (rozmiar i
#      SHA-256). Wszystkie pliki sa najpierw otwierane z blokada, sprawdzane, a potem kasowane przez TEN SAM uchwyt, wiec podmiana
#      miedzy sprawdzeniem a kasowaniem nie jest mozliwa. Katalogi usuwamy tylko puste: nieznany plik zawsze zostaje.
#   3. Kazda watpliwosc konczy sie odmowa. Komunikat zaczyna sie od [ZB-SAFE:<kod>].

$ZbManifestName = 'ZENBRIDGE_GAME_COPY.txt'
$ZbManifestHeader = 'ZENBRIDGE-GAME-COPY 1'

if (-not ('ZenBridge.SafeFsV1' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Win32.SafeHandles;

namespace ZenBridge {
  public sealed class FsInfoV1 {
    public string FinalPath; public string Identity; public bool IsDirectory; public bool IsReparse; public long Links; public long Size;
  }
  public sealed class FsEntryV1 { public string Relative; public bool IsDirectory; public bool IsReparse; }

  public static class SafeFsV1 {
    [StructLayout(LayoutKind.Sequential)] struct ByHandleInfo {
      public uint Attributes; public uint C1, C2, A1, A2, W1, W2; public uint VolumeSerial; public uint SizeHigh, SizeLow; public uint Links; public uint IndexHigh, IndexLow;
    }
    [StructLayout(LayoutKind.Sequential)] struct BasicInfo { public long Creation, Access, Write, Change; public uint Attributes; }
    [StructLayout(LayoutKind.Sequential)] struct DispositionInfo { public int Delete; }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern SafeFileHandle CreateFileW(string name, uint access, uint share, IntPtr security, uint disposition, uint flags, IntPtr template);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern uint GetFinalPathNameByHandleW(SafeFileHandle handle, StringBuilder path, uint size, uint flags);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool GetFileInformationByHandle(SafeFileHandle handle, out ByHandleInfo info);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool SetFileInformationByHandle(SafeFileHandle handle, int cls, ref BasicInfo info, uint size);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool SetFileInformationByHandle(SafeFileHandle handle, int cls, ref DispositionInfo info, uint size);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern uint GetFileAttributesW(string name);

    const uint ShareRead = 1, ShareWrite = 2, ShareDelete = 4, OpenExisting = 3;
    const uint BackupSemantics = 0x02000000, OpenReparse = 0x00200000;
    const uint AttrDirectory = 0x10, AttrReparse = 0x400, AttrReadOnly = 1, AttrNormal = 0x80;
    const uint AccessDelete = 0x00010000, ReadData = 1, ReadAttributes = 0x80, WriteAttributes = 0x100;

    static string Long(string path) {
      if (path.StartsWith(@"\\?\")) return path;
      if (path.StartsWith(@"\\")) return @"\\?\UNC\" + path.Substring(2);
      return @"\\?\" + path;
    }
    static SafeFileHandle Open(string path, uint access, uint share, uint flags) {
      SafeFileHandle h = CreateFileW(Long(path), access, share, IntPtr.Zero, OpenExisting, flags | BackupSemantics, IntPtr.Zero);
      if (h.IsInvalid) { int e = Marshal.GetLastWin32Error(); h.Dispose(); throw new Win32Exception(e, path + ": " + new Win32Exception(e).Message); }
      return h;
    }
    static void Fail(string path) { int e = Marshal.GetLastWin32Error(); throw new Win32Exception(e, path + ": " + new Win32Exception(e).Message); }

    // Nazwa istnieje (takze jako zerwany link).
    public static bool Exists(string path) { return GetFileAttributesW(Long(path)) != 0xFFFFFFFF; }

    public static FsInfoV1 Describe(SafeFileHandle h, string label) {
      ByHandleInfo i;
      if (!GetFileInformationByHandle(h, out i)) Fail(label);
      StringBuilder b = new StringBuilder(33000);
      uint n = GetFinalPathNameByHandleW(h, b, (uint)b.Capacity, 0);
      if (n == 0 || n >= b.Capacity) Fail(label);
      string p = b.ToString();
      if (p.StartsWith(@"\\?\UNC\")) p = @"\\" + p.Substring(8); else if (p.StartsWith(@"\\?\")) p = p.Substring(4);
      FsInfoV1 r = new FsInfoV1();
      r.FinalPath = p;
      r.Identity = i.VolumeSerial.ToString("X8") + "-" + i.IndexHigh.ToString("X8") + i.IndexLow.ToString("X8");
      r.IsDirectory = (i.Attributes & AttrDirectory) != 0;
      r.IsReparse = (i.Attributes & AttrReparse) != 0;
      r.Links = i.Links;
      r.Size = ((long)i.SizeHigh << 32) | i.SizeLow;
      return r;
    }
    // follow = true: opis celu linku; false: opis samego linku.
    public static FsInfoV1 Describe(string path, bool follow) {
      using (SafeFileHandle h = Open(path, ReadAttributes, ShareRead | ShareWrite | ShareDelete, follow ? 0 : OpenReparse)) return Describe(h, path);
    }
    // Uchwyt bez zgody na usuniecie: dopoki jest otwarty, katalogu ani zadnego jego przodka nie da sie przeniesc ani podmienic.
    public static SafeFileHandle HoldDirectory(string path) { return Open(path, ReadData | ReadAttributes, ShareRead | ShareWrite, OpenReparse); }

    // Drzewo bez wchodzenia w linki.
    public static List<FsEntryV1> List(string root) {
      List<FsEntryV1> result = new List<FsEntryV1>();
      Walk(root.TrimEnd('\\'), "", result);
      return result;
    }
    static void Walk(string root, string relative, List<FsEntryV1> result) {
      DirectoryInfo dir = new DirectoryInfo(relative.Length == 0 ? root + "\\" : root + "\\" + relative);
      foreach (FileSystemInfo item in dir.GetFileSystemInfos()) {
        FsEntryV1 e = new FsEntryV1();
        e.Relative = relative.Length == 0 ? item.Name : relative + "\\" + item.Name;
        e.IsDirectory = (item.Attributes & FileAttributes.Directory) != 0;
        e.IsReparse = (item.Attributes & FileAttributes.ReparsePoint) != 0;
        result.Add(e);
        if (e.IsDirectory && !e.IsReparse) Walk(root, e.Relative, result);
      }
    }
    static string Hash(SafeFileHandle h) {
      // Strumien nie moze zamknac uchwytu: uchwyt trzyma blokade do konca operacji.
      using (SafeFileHandle view = new SafeFileHandle(h.DangerousGetHandle(), false))
      using (FileStream s = new FileStream(view, FileAccess.Read, 1 << 20))
      using (SHA256 sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(s)).Replace("-", "").ToLowerInvariant();
    }
    public static string HashFile(string path) {
      using (SafeFileHandle h = Open(path, ReadData | ReadAttributes, ShareRead, OpenReparse)) return Hash(h);
    }

    static void MarkDeleted(SafeFileHandle h, string label, bool clearReadOnly) {
      if (clearReadOnly) {
        ByHandleInfo i;
        if (!GetFileInformationByHandle(h, out i)) Fail(label);
        if ((i.Attributes & AttrReadOnly) != 0) {
          BasicInfo basic = new BasicInfo();
          uint rest = i.Attributes & ~AttrReadOnly;
          basic.Attributes = rest == 0 ? AttrNormal : rest;
          if (!SetFileInformationByHandle(h, 0, ref basic, (uint)Marshal.SizeOf(typeof(BasicInfo)))) Fail(label);
        }
      }
      DispositionInfo d = new DispositionInfo(); d.Delete = 1;
      if (!SetFileInformationByHandle(h, 4, ref d, (uint)Marshal.SizeOf(typeof(DispositionInfo)))) Fail(label);
    }
    // Usuwa katalog tylko wtedy, gdy jest pusty i lezy dokladnie tam, gdzie oczekiwano. Nigdy nie jest rekurencyjne.
    public static void RemoveEmptyDirectory(string path) {
      using (SafeFileHandle h = Open(path, AccessDelete | ReadAttributes | WriteAttributes, ShareRead | ShareWrite | ShareDelete, OpenReparse)) {
        FsInfoV1 i = Describe(h, path);
        if (!i.IsDirectory || i.IsReparse || !String.Equals(i.FinalPath, path, StringComparison.OrdinalIgnoreCase)) throw new IOException("katalog zmienil sie: " + path);
        MarkDeleted(h, path, true);
      }
    }

    // Zbior plikow zablokowanych (nikt nie moze ich zmienic, przeniesc ani podmienic) i sprawdzonych; usuwany przez te same uchwyty.
    public sealed class LockedFiles : IDisposable {
      readonly List<SafeFileHandle> handles = new List<SafeFileHandle>();
      readonly List<string> paths = new List<string>();
      public string Add(string path, long size, string sha256) {
        SafeFileHandle h;
        try { h = Open(path, AccessDelete | ReadData | ReadAttributes | WriteAttributes, ShareRead, OpenReparse); }
        catch (Win32Exception e) { return "nie mozna zablokowac pliku (uzywany albo brak uprawnien): " + e.Message; }
        handles.Add(h); paths.Add(path);
        FsInfoV1 i = Describe(h, path);
        if (i.IsDirectory || i.IsReparse) return "nie jest zwyklym plikiem: " + path;
        if (!String.Equals(i.FinalPath, path, StringComparison.OrdinalIgnoreCase)) return "lezy gdzie indziej: " + path + " -> " + i.FinalPath;
        if (i.Links != 1) return "ma dodatkowe twarde dowiazania: " + path;
        if (i.Size != size || Hash(h) != sha256) return "zmieniony od instalacji: " + path;
        return null;
      }
      public int DeleteAll() {
        for (int k = 0; k < handles.Count; ++k) { MarkDeleted(handles[k], paths[k], true); handles[k].Dispose(); }
        return handles.Count;
      }
      public void Dispose() { foreach (SafeFileHandle h in handles) h.Dispose(); }
    }
  }
}
'@
}

function Stop-Zb([string]$Code, [string]$Text) { throw "[ZB-SAFE:$Code] $Text" }

# Pelna sciezka bez rozwiazywania linkow. Wzgledna liczymy od biezacego katalogu POWERSHELLA; [IO.Path]::GetFullPath liczy od
# katalogu procesu, ktory bywa inny, i wtedy sprawdzany bylby inny katalog niz uzywany.
function Get-ZbFullPath([string]$Path, [string]$What) {
    if ([string]::IsNullOrWhiteSpace($Path)) { Stop-Zb 'path_invalid' "${What}: pusta sciezka." }
    if ($Path -match '^[\\/]{2}[?.][\\/]') { Stop-Zb 'path_invalid' "${What}: sciezki urzadzen (\\?\, \\.\) nie sa obslugiwane: $Path" }
    if ($Path -match '[*?<>|"\x00-\x1f]') { Stop-Zb 'path_invalid' "${What}: niedozwolone znaki w sciezce: $Path" }
    if ($Path -match '[\\/].*:') { Stop-Zb 'path_invalid' "${What}: niedozwolony dwukropek w sciezce: $Path" }
    foreach ($part in ($Path -split '[\\/]')) {
        if ($part -ne '.' -and $part -ne '..' -and $part -match '[. ]$') { Stop-Zb 'path_invalid' "${What}: nazwa katalogu konczy sie kropka albo spacja, a Windows ja po cichu zmienia: $Path" }
    }
    $provider = $null; $psDrive = $null
    try { $raw = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path, [ref]$provider, [ref]$psDrive) }
    catch { Stop-Zb 'path_invalid' "${What}: nie ma takiego dysku albo sciezka jest niepoprawna: $Path" }
    if ($provider.Name -ne 'FileSystem') { Stop-Zb 'path_invalid' "${What}: to nie jest sciezka na dysku: $Path" }
    $full = [IO.Path]::GetFullPath($raw)
    if ($full.Length -gt 2 -and $full.Substring(2).Contains(':')) { Stop-Zb 'path_invalid' "${What}: niedozwolony dwukropek w sciezce: $Path" }
    if ($full.Length -gt 3) { $full = $full.TrimEnd('\') }
    return $full
}

# Rzeczywista sciezka: istniejaca czesc rozwiazana przez Windows, brakujaca koncowka dopisana bez zmian.
function Resolve-ZbPath([string]$Path, [string]$What, [switch]$AllowNetwork) {
    $full = Get-ZbFullPath $Path $What
    $existing = $full; $rest = @()
    while (-not [ZenBridge.SafeFsV1]::Exists($existing)) {
        $parent = [IO.Path]::GetDirectoryName($existing)
        if (-not $parent) { Stop-Zb 'path_invalid' "${What}: nie ma takiego dysku: $full" }
        $rest = @([IO.Path]::GetFileName($existing)) + $rest
        $existing = $parent
    }
    try { $info = [ZenBridge.SafeFsV1]::Describe($existing, $true) }
    catch { Stop-Zb 'path_ambiguous' "${What}: nie mozna ustalic, na co wskazuje ${existing}: $($_.Exception.Message)" }
    if ($rest.Count -gt 0 -and -not $info.IsDirectory) { Stop-Zb 'path_invalid' "${What}: $existing nie jest katalogiem." }
    $real = $info.FinalPath
    if ($real -notmatch '^[A-Za-z]:\\') {
        if (-not ($AllowNetwork -and $real.StartsWith('\\'))) { Stop-Zb 'path_ambiguous' "${What}: wymagany jest lokalny dysk z litera, a $full wskazuje na $real" }
    }
    foreach ($part in $rest) { $real = $real.TrimEnd('\') + '\' + $part }
    if ($real.Length -gt 3) { $real = $real.TrimEnd('\') }
    return $real
}

function Test-ZbSame([string]$A, [string]$B) { return $A.TrimEnd('\').Equals($B.TrimEnd('\'), [StringComparison]::OrdinalIgnoreCase) }
# Czy $Child lezy wewnatrz $Parent (z granica katalogu: C:\Gry2 nie lezy w C:\Gry).
function Test-ZbInside([string]$Child, [string]$Parent) { return $Child.StartsWith($Parent.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) -and -not (Test-ZbSame $Child $Parent) }

# Identyfikatory katalogu i wszystkich istniejacych przodkow.
function Get-ZbIdentityChain([string]$Path) {
    $chain = @(); $current = $Path
    while ($current) {
        if ([ZenBridge.SafeFsV1]::Exists($current)) {
            try { $chain += [ZenBridge.SafeFsV1]::Describe($current, $true).Identity } catch { }  # przodek bez prawa odczytu: zostaje porownanie sciezek
        }
        $current = [IO.Path]::GetDirectoryName($current)
    }
    return , $chain
}

# 'same' | 'inside' (A w B) | 'contains' (A zawiera B) | $null, po sciezkach i po identyfikatorach.
function Get-ZbRelation([string]$A, [string]$B) {
    if (Test-ZbSame $A $B) { return 'same' }
    if (Test-ZbInside $A $B) { return 'inside' }
    if (Test-ZbInside $B $A) { return 'contains' }
    if ([ZenBridge.SafeFsV1]::Exists($B)) {
        try { $idB = [ZenBridge.SafeFsV1]::Describe($B, $true).Identity } catch { Stop-Zb 'path_ambiguous' "Nie mozna sprawdzic katalogu $B" }
        if ((Get-ZbIdentityChain $A) -contains $idB) { return 'inside' }
    }
    if ([ZenBridge.SafeFsV1]::Exists($A)) {
        try { $idA = [ZenBridge.SafeFsV1]::Describe($A, $true).Identity } catch { Stop-Zb 'path_ambiguous' "Nie mozna sprawdzic katalogu $A" }
        if ((Get-ZbIdentityChain $B) -contains $idA) { return 'contains' }
    }
    return $null
}

# Katalogi, ktore nie moga byc celem ani lezec wewnatrz celu.
function Get-ZbProtectedDirs {
    $dirs = @($env:SystemRoot, $env:SystemDrive + '\', $env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:ProgramW6432, $env:ProgramData, $env:PUBLIC,
              $env:USERPROFILE, $env:APPDATA, $env:LOCALAPPDATA, $env:TEMP, $env:TMP, $env:OneDrive, $env:OneDriveConsumer, $env:OneDriveCommercial)
    if ($env:HOMEDRIVE -and $env:HOMEPATH) { $dirs += ($env:HOMEDRIVE + $env:HOMEPATH) }
    if ($env:USERPROFILE) { foreach ($n in 'Desktop', 'Documents', 'Downloads', 'Pictures', 'Videos', 'Music', 'Saved Games', 'AppData', 'AppData\LocalLow') { $dirs += (Join-Path $env:USERPROFILE $n) } }
    foreach ($n in 'Desktop', 'MyDocuments', 'MyPictures', 'MyVideos', 'MyMusic', 'ApplicationData', 'LocalApplicationData', 'CommonApplicationData', 'CommonDesktopDirectory', 'CommonDocuments', 'ProgramFiles', 'ProgramFilesX86', 'Windows', 'System', 'UserProfile') {
        $dirs += [Environment]::GetFolderPath($n)
    }
    $list = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList'
    $profiles = (Get-ItemProperty -LiteralPath $list -ErrorAction SilentlyContinue).ProfilesDirectory
    if ($profiles) {
        $profiles = [Environment]::ExpandEnvironmentVariables($profiles); $dirs += $profiles
        $dirs += @(Get-ChildItem -LiteralPath $profiles -Directory -Force -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
    }
    foreach ($key in @(Get-ChildItem -LiteralPath $list -ErrorAction SilentlyContinue)) {
        $dir = (Get-ItemProperty -LiteralPath $key.PSPath -ErrorAction SilentlyContinue).ProfileImagePath
        if ($dir) { $dirs += [Environment]::ExpandEnvironmentVariables($dir) }
    }
    return @($dirs | Where-Object { $_ -and $_ -match '^[A-Za-z]:\\' } | Select-Object -Unique)
}

# Sprawdza cel kopii gry i zwraca jego rzeczywista sciezke. Niczego nie zmienia na dysku.
#   GamePath    - oryginalna gra (nie moze byc celem, przodkiem ani potomkiem celu)
#   PackageRoot - katalog ZenBridge (cel moze lezec w nim tylko jako game-copy albo game-copy-*)
#   Sources     - inne katalogi zrodlowe (np. pliki Union)
function Assert-ZbTargetAllowed([string]$Target, [string]$GamePath, [string]$PackageRoot, [string[]]$Sources = @()) {
    $full = Get-ZbFullPath $Target 'Kopia gry'
    $real = Resolve-ZbPath $Target 'Kopia gry'
    foreach ($p in $full, $real) { if ([IO.Path]::GetPathRoot($p).TrimEnd('\') -eq $p.TrimEnd('\')) { Stop-Zb 'drive_root' "Katalog glowny dysku nie moze byc kopia gry: $p" } }
    if ([ZenBridge.SafeFsV1]::Exists($full)) {
        $self = [ZenBridge.SafeFsV1]::Describe($full, $false)
        if ($self.IsReparse) { Stop-Zb 'target_is_link' "$full jest linkiem albo punktem montowania (prowadzi do $real). Podaj zwykly katalog." }
        if (-not $self.IsDirectory) { Stop-Zb 'target_is_file' "$full jest plikiem." }
    }
    if ($GamePath) {
        $game = Resolve-ZbPath $GamePath 'Gra' -AllowNetwork
        switch (Get-ZbRelation $real $game) {
            'same' { Stop-Zb 'overlaps_game' "Kopia gry nie moze byc oryginalna instalacja: $real" }
            'inside' { Stop-Zb 'overlaps_game' "Kopia gry nie moze lezec wewnatrz oryginalnej instalacji: $real" }
            'contains' { Stop-Zb 'overlaps_game' "Katalog $real zawiera oryginalna gre ($game), wiec nie moze byc kopia gry." }
        }
    }
    $package = Resolve-ZbPath $PackageRoot 'Katalog ZenBridge' -AllowNetwork
    switch (Get-ZbRelation $real $package) {
        'same' { Stop-Zb 'overlaps_zenbridge' "Katalog ZenBridge nie moze byc kopia gry: $real" }
        'contains' { Stop-Zb 'overlaps_zenbridge' "Katalog $real zawiera ZenBridge, wiec nie moze byc kopia gry." }
        'inside' {
            $inner = if (Test-ZbInside $real $package) { $real.Substring($package.TrimEnd('\').Length + 1) } else { '' }
            if ($inner -notmatch '^game-copy(-[A-Za-z0-9_-]+)?$') { Stop-Zb 'overlaps_zenbridge' "Wewnatrz katalogu ZenBridge kopia gry moze byc tylko w game-copy albo game-copy-<nazwa>: $real" }
        }
    }
    foreach ($source in $Sources) {
        if (-not $source) { continue }
        $src = Get-ZbFullPath $source 'Katalog zrodlowy'
        if (-not [ZenBridge.SafeFsV1]::Exists($src)) { continue }
        if (Get-ZbRelation $real (Resolve-ZbPath $src 'Katalog zrodlowy' -AllowNetwork)) { Stop-Zb 'overlaps_source' "Kopia gry ($real) i katalog zrodlowy ($src) nie moga sie pokrywac." }
    }
    if ($real -match '^[A-Za-z]:\\(\$Recycle\.Bin|System Volume Information|Recovery|Boot|EFI|\$WinREAgent)(\\|$)') { Stop-Zb 'protected' "Katalog systemowy: $real" }
    foreach ($dir in Get-ZbProtectedDirs) {
        if (-not [ZenBridge.SafeFsV1]::Exists($dir)) { continue }
        try { $prot = Resolve-ZbPath $dir 'Katalog chroniony' -AllowNetwork } catch { $prot = $dir }
        try { $relation = Get-ZbRelation $real $prot } catch { $relation = $null }  # sciezki sa juz porownane; cudzy profil moze nie dac odczytac identyfikatora
        if ($relation -eq 'same' -or $relation -eq 'contains') { Stop-Zb 'protected' "Katalog chroniony (systemowy albo profil uzytkownika): $real" }
    }
    if ($env:SystemRoot -and (Get-ZbRelation $real (Resolve-ZbPath $env:SystemRoot 'Windows')) -eq 'inside') { Stop-Zb 'protected' "Katalog wewnatrz Windows: $real" }
    return $real
}

# Blokuje istniejacy katalog celu przed podmiana i sprawdza, ze to wciaz ten sam, zwykly katalog. Zwraca uchwyt (zamknij po pracy).
function Lock-ZbDirectory([string]$RealPath) {
    try { $handle = [ZenBridge.SafeFsV1]::HoldDirectory($RealPath) } catch { Stop-Zb 'target_busy' "Nie mozna zablokowac katalogu ${RealPath}: $($_.Exception.Message)" }
    $info = [ZenBridge.SafeFsV1]::Describe($handle, $RealPath)
    if (-not $info.IsDirectory -or $info.IsReparse -or -not (Test-ZbSame $info.FinalPath $RealPath)) {
        $handle.Dispose()
        Stop-Zb 'target_changed' "Katalog $RealPath zmienil sie w trakcie sprawdzania (teraz: $($info.FinalPath)). Nic nie zmieniono."
    }
    return $handle
}

# Zapisuje manifest kopii (kazdy plik z rozmiarem i SHA-256) oraz kwit po stronie ZenBridge. Wywolywac na koncu instalacji.
function Write-ZbManifest([string]$RealPath, [string]$GamePath, [string]$ReceiptFile) {
    $path = Join-Path $RealPath $ZbManifestName
    $files = New-Object System.Collections.Generic.List[string]; $dirs = New-Object System.Collections.Generic.List[string]
    foreach ($e in [ZenBridge.SafeFsV1]::List($RealPath)) {
        if ($e.IsReparse) { Stop-Zb 'link_in_copy' "W kopii gry jest link: $($e.Relative)" }
        if ($e.IsDirectory) { $dirs.Add("D $($e.Relative)"); continue }
        if ($e.Relative -ieq $ZbManifestName) { continue }
        $item = Join-Path $RealPath $e.Relative
        $files.Add(('F {0} {1} {2}' -f [ZenBridge.SafeFsV1]::HashFile($item), ([IO.FileInfo]$item).Length, $e.Relative))
    }
    $id = [guid]::NewGuid().ToString()
    $lines = @($ZbManifestHeader, "id=$id", "target=$RealPath", "identity=$([ZenBridge.SafeFsV1]::Describe($RealPath, $false).Identity)", "source=$GamePath",
               "created=$((Get-Date).ToString('s'))", "files=$($files.Count)", "dirs=$($dirs.Count)") + $files + $dirs + 'END'
    [IO.File]::WriteAllText($path, (($lines -join "`n") + "`n"), (New-Object Text.UTF8Encoding($false)))
    $receipts = @(Read-ZbReceipts $ReceiptFile | Where-Object { -not (Test-ZbSame $_.target $RealPath) })
    $receipts += [pscustomobject]@{ id = $id; target = $RealPath; manifest_sha256 = [ZenBridge.SafeFsV1]::HashFile($path) }
    [IO.File]::WriteAllText($ReceiptFile, (@{ game_copies = @($receipts) } | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
}

function Read-ZbReceipts([string]$ReceiptFile) {
    if (-not (Test-Path -LiteralPath $ReceiptFile -PathType Leaf)) { return }
    try { $data = [IO.File]::ReadAllText($ReceiptFile) | ConvertFrom-Json } catch { return }  # uszkodzony kwit = brak kwitu = odmowa odtworzenia
    foreach ($r in @($data.game_copies)) { if ($r -and $r.id -and $r.target -and $r.manifest_sha256) { $r } }
}

# Usuwa zawartosc kopii gry WYLACZNIE wtedy, gdy kazdy jej element zgadza sie z manifestem instalatora. Katalog glowny kopii zostaje (pusty).
# Najpierw sprawdza i blokuje wszystko; do konca sprawdzania niczego nie kasuje. AfterVerify sluzy testom wyscigu.
function Clear-ZbGameCopy([string]$RealPath, [string]$ReceiptFile, [scriptblock]$AfterVerify) {
    $manifestPath = Join-Path $RealPath $ZbManifestName
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { Stop-Zb 'manifest_missing' "W $RealPath nie ma manifestu instalatora ($ZbManifestName), wiec nie wiadomo, czy to kopia utworzona przez ZenBridge." }
    $locked = New-Object ZenBridge.SafeFsV1+LockedFiles
    try {
        $manifestHash = [ZenBridge.SafeFsV1]::HashFile($manifestPath)
        $receipt = @(Read-ZbReceipts $ReceiptFile | Where-Object { Test-ZbSame $_.target $RealPath })
        if ($receipt.Count -ne 1) { Stop-Zb 'receipt_missing' "Ta instalacja ZenBridge nie ma zapisu, ze utworzyla kopie w $RealPath." }
        if ($receipt[0].manifest_sha256 -ne $manifestHash) { Stop-Zb 'manifest_invalid' "Manifest w $RealPath zmienil sie od instalacji." }
        $problem = $locked.Add($manifestPath, ([IO.FileInfo]$manifestPath).Length, $manifestHash)
        if ($problem) { Stop-Zb 'manifest_invalid' $problem }

        # Plik jest juz zablokowany przez nas z prawem do usuniecia, wiec czytajacy musi na nie pozwolic (inaczej Windows odmawia odczytu).
        $stream = New-Object IO.FileStream($manifestPath, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::Read -bor [IO.FileShare]::Delete))
        $reader = New-Object IO.StreamReader($stream, (New-Object Text.UTF8Encoding($false, $true)))
        try { $lines = @($reader.ReadToEnd().TrimEnd("`n") -split "`n") } finally { $reader.Dispose() }
        if ($lines.Count -lt 9 -or $lines[0] -cne $ZbManifestHeader -or $lines[-1] -cne 'END') { Stop-Zb 'manifest_invalid' 'Manifest jest niekompletny albo ma nieznany format.' }
        $head = @{}; $files = @{}; $dirs = @{}
        foreach ($line in $lines[1..($lines.Count - 2)]) {
            if ($line -cmatch '^F ([0-9a-f]{64}) (\d+) (.+)$') { $rel = $Matches[3]; $value = @($Matches[1], [long]$Matches[2]); $into = $files }
            elseif ($line -cmatch '^D (.+)$') { $rel = $Matches[1]; $value = $true; $into = $dirs }
            elseif ($line -cmatch '^(id|target|identity|source|created|files|dirs)=(.*)$' -and -not $head.ContainsKey($Matches[1])) { $head[$Matches[1]] = $Matches[2]; continue }
            else { Stop-Zb 'manifest_invalid' "Nieznany wiersz manifestu: $line" }
            if ($rel -match '^[\\/]|[:*?"<>|/]|(^|\\)\.\.?(\\|$)|\\\\|\\$' -or $files.ContainsKey($rel) -or $dirs.ContainsKey($rel)) { Stop-Zb 'manifest_invalid' "Niedozwolona sciezka w manifescie: $rel" }
            $into[$rel] = $value
        }
        if ($head.Count -ne 7 -or $head.id -ne $receipt[0].id -or [int]$head.files -ne $files.Count -or [int]$head.dirs -ne $dirs.Count -or $files.Count -eq 0) { Stop-Zb 'manifest_invalid' 'Manifest jest niespojny.' }
        if (-not (Test-ZbSame $head.target $RealPath) -or $head.identity -ne [ZenBridge.SafeFsV1]::Describe($RealPath, $false).Identity) {
            Stop-Zb 'manifest_location' "Manifest opisuje inny katalog ($($head.target)). Kopia zostala przeniesiona, skopiowana albo podmieniona."
        }

        $present = [ZenBridge.SafeFsV1]::List($RealPath)
        $unknown = @($present | Where-Object { $_.Relative -ine $ZbManifestName -and ($_.IsReparse -or -not $(if ($_.IsDirectory) { $dirs.ContainsKey($_.Relative) } else { $files.ContainsKey($_.Relative) })) } | ForEach-Object { $_.Relative })
        if ($unknown.Count -gt 0) { Stop-Zb 'unknown_files' "W kopii gry sa pliki, ktorych instalator nie utworzyl ($($unknown.Count)): $(($unknown | Select-Object -First 10) -join ', ')." }
        if ($present.Count -ne $files.Count + $dirs.Count + 1) { Stop-Zb 'manifest_mismatch' 'W kopii gry brakuje plikow z manifestu.' }
        foreach ($rel in $files.Keys) {
            $problem = $locked.Add((Join-Path $RealPath $rel), $files[$rel][1], $files[$rel][0])
            if ($problem) { Stop-Zb 'file_changed' "Plik w kopii gry: $problem" }
        }
        if ($AfterVerify) { & $AfterVerify }

        [void]$locked.DeleteAll()
        foreach ($rel in @($dirs.Keys | Sort-Object -Property Length -Descending)) {
            try { [ZenBridge.SafeFsV1]::RemoveEmptyDirectory((Join-Path $RealPath $rel)) }
            catch { Stop-Zb 'appeared_during_removal' "Katalog $rel nie jest pusty albo zmienil sie w trakcie: zostal bez zmian. $($_.Exception.Message)" }
        }
        if ([ZenBridge.SafeFsV1]::List($RealPath).Count -ne 0) { Stop-Zb 'appeared_during_removal' "W trakcie odtwarzania w $RealPath pojawily sie nowe pliki. Zostaly bez zmian." }
    } finally { $locked.Dispose() }
}

# Usuwa odtwarzalny katalog roboczy o STALEJ nazwie wewnatrz projektu (skrypty deweloperskie). Odmawia, gdy sciezka albo cokolwiek w drzewie
# jest linkiem lub gdy katalog nie lezy scisle wewnatrz $Within.
function Remove-ZbWorkDirectory([string]$Path, [string]$Within) {
    $full = Get-ZbFullPath $Path 'Katalog roboczy'
    if (-not [ZenBridge.SafeFsV1]::Exists($full)) { return }
    $real = Resolve-ZbPath $full 'Katalog roboczy'; $base = Resolve-ZbPath $Within 'Katalog nadrzedny'
    if ([ZenBridge.SafeFsV1]::Describe($full, $false).IsReparse) { Stop-Zb 'target_is_link' "$full jest linkiem." }
    if ((Get-ZbRelation $real $base) -ne 'inside' -or -not (Test-ZbInside $real $base)) { Stop-Zb 'outside' "$real nie lezy wewnatrz $base." }
    $hold = Lock-ZbDirectory $real
    try {
        $items = [ZenBridge.SafeFsV1]::List($real)
        $links = @($items | Where-Object { $_.IsReparse })
        if ($links.Count -gt 0) { Stop-Zb 'link_in_copy' "W $real jest link: $($links[0].Relative)" }
        foreach ($e in $items) { if (-not $e.IsDirectory) { $p = Join-Path $real $e.Relative; [IO.File]::SetAttributes($p, 'Normal'); [IO.File]::Delete($p) } }
        foreach ($e in @($items | Where-Object { $_.IsDirectory } | Sort-Object -Property { $_.Relative.Length } -Descending)) { [ZenBridge.SafeFsV1]::RemoveEmptyDirectory((Join-Path $real $e.Relative)) }
    } finally { $hold.Dispose() }
    [ZenBridge.SafeFsV1]::RemoveEmptyDirectory($real)
}
