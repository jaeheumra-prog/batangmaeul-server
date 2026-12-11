$ErrorActionPreference = 'Stop'
$stateDir = Join-Path $env:LOCALAPPDATA 'BatangMaeul'
$cache = Join-Path $stateDir 'release-session.xml'
$base = 'https://13.51.242.46/api/v1'
$sessionToken = $null
if (Test-Path -LiteralPath $cache) {
    $entry = Import-Clixml -LiteralPath $cache
    if ($entry.Expires -gt [DateTime]::UtcNow.AddMinutes(2)) {
        $sessionToken = $entry.Credential.GetNetworkCredential().Password
    }
}
if (!$sessionToken) {
    $account = Import-Clixml -LiteralPath (Join-Path $stateDir 'admin.credential.xml')
    $body = @{ username = $account.UserName; password = $account.GetNetworkCredential().Password } | ConvertTo-Json -Compress
    $session = Invoke-RestMethod -TimeoutSec 20 -Method Post -Uri "$base/auth/login" -ContentType 'application/json' -Body $body
    if (!$session.is_admin) { throw 'App administrator privileges are required' }
    $sessionToken = $session.access_token
    $secret = ConvertTo-SecureString $sessionToken -AsPlainText -Force
    [PSCustomObject]@{
        Credential = [PSCredential]::new('release', $secret)
        Expires = [DateTime]::UtcNow.AddSeconds($session.expires_in)
    } | Export-Clixml -LiteralPath $cache
}
$headers = @{ Authorization = "Bearer $sessionToken" }
$job = Invoke-RestMethod -TimeoutSec 20 -Headers $headers -Uri "$base/admin/windows-release"
if ($job.status -in @('queued', 'building')) {
    $python = Join-Path (Split-Path $PSScriptRoot) '.venv/Scripts/python.exe'
    $sessionToken | & $python (Join-Path $PSScriptRoot 'release_worker.py')
    exit $LASTEXITCODE
}
