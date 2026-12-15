# Klient backendu offline (zenbridge-offline.exe) dla skryptow PowerShell.
# Protokol: jedna linia JSON na zadanie {"id","command","params"}, jedna linia JSON na odpowiedz.
# Jeden proces = jedna sesja: open_world zwraca identyfikator sesji, kolejne polecenia go uzywaja.
#
# Uzycie (dot-source):
#   . scripts\offline\OfflineClient.ps1
#   $c = New-OfflineClient -Root $root
#   $r = Invoke-Offline $c 'open_world' @{ path = '...ZEN' }
#   $c.Close()

Set-StrictMode -Version Latest

function New-OfflineClient {
    param([Parameter(Mandatory)][string]$Root)
    $exe = Join-Path $Root 'build\integration-x64\src\offline\Release\zenbridge-offline.exe'
    if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe. Zbuduj cel zenbridge-offline." }
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.WorkingDirectory = $Root
    $psi.UseShellExecute = $false
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    # stderr musi byc odczytywany od razu: backend pisze tu duzo (np. komunikaty VDF przy montazu). Niezaczytany
    # potok zapelnia sie, backend blokuje sie na zapisie, a klient czeka na stdout (zawieszenie serii wywolan).
    $client = [pscustomobject]@{ Process = $p; Next = 1; Root = $Root; StderrTask = $p.StandardError.ReadToEndAsync() }
    $client | Add-Member -MemberType ScriptMethod -Name Close -Value {
        if (-not $this.Process.HasExited) {
            try { $this.Process.StandardInput.Close() } catch {}
            if (-not $this.Process.WaitForExit(20000)) { $this.Process.Kill() }
        }
    }
    return $client
}

# Wysyla polecenie i zwraca obiekt odpowiedzi. Blad backendu (ok=false) rzuca wyjatek z kodem i komunikatem.
function Invoke-Offline {
    param(
        [Parameter(Mandatory)]$Client,
        [Parameter(Mandatory)][string]$Command,
        [hashtable]$Params = @{},
        [switch]$AllowError
    )
    $id = $Client.Next
    $Client.Next = $Client.Next + 1
    $req = @{ id = $id; command = $Command; params = $Params } | ConvertTo-Json -Depth 12 -Compress
    $Client.Process.StandardInput.WriteLine($req)
    $Client.Process.StandardInput.Flush()
    $line = $Client.Process.StandardOutput.ReadLine()
    if ($null -eq $line) {
        $err = $Client.StderrTask.Result
        throw "Backend offline zakonczyl dzialanie podczas '$Command'. stderr: $err"
    }
    $resp = $line | ConvertFrom-Json
    if (-not $resp.ok) {
        if ($AllowError) { return $resp }
        throw ("Polecenie '{0}' zwrocilo blad: {1} - {2}" -f $Command, $resp.error.code, $resp.error.message)
    }
    return $resp.result
}
