$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$root = (Resolve-Path .).Path
$python = Join-Path $root '.lab/venv/Scripts/python.exe'
$db = Get-Content -Raw -LiteralPath .env | ConvertFrom-StringData
if ($db.APP_ENV -ne 'meeting-lab' -or $db.DB_PORT -ne '55473' -or $db.DB_HOST -ne '127.0.0.1' -or $db.POSTGRES_DB -ne 'elf_meeting_lab') {throw 'Expected the local meeting lab settings'}
foreach ($name in @('DB_HOST','DB_PORT','POSTGRES_DB','POSTGRES_USER','POSTGRES_PASSWORD','JWT_SECRET','APP_ENV','LIVEKIT_KEY','LIVEKIT_SECRET')) {
    [Environment]::SetEnvironmentVariable($name, $db[$name], 'Process')
}
$adapter = Get-NetIPAddress -AddressFamily IPv4 | Where-Object InterfaceAlias -Like 'vEthernet (WSL*' | Select-Object -First 1
if (!$adapter) {throw 'Docker Desktop WSL virtual network adapter required'}
$env:LAB_MEDIA_IP = $adapter.IPAddress
@"
port: 17880
bind_addresses: ["127.0.0.1"]
rtc:
  node_ip: $env:LAB_MEDIA_IP
  enable_loopback_candidate: true
  tcp_port: 0
  udp_port: 17882
  use_external_ip: false
  ips:
    includes: ["$($env:LAB_MEDIA_IP)/32"]
keys:
  $($db.LIVEKIT_KEY): $($db.LIVEKIT_SECRET)
"@ | Set-Content .lab/livekit.yaml -Encoding ascii
docker compose -p elfmeetinglab -f compose.meeting-lab.yaml up -d --wait
if ($LASTEXITCODE) { throw 'Lab database failed' }
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
function Start-LabProcess($port, $exe, $arguments, $log) {
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
        Write-Output "Port $port is already listening."
        return
    }
    $process = Start-Process $exe -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput ".lab/$log.stdout" -RedirectStandardError ".lab/$log.stderr"
    $process.Id | Set-Content ".lab/$log.pid"
}
Start-LabProcess 17880 '.lab/livekit/livekit-server.exe' @('--config','.lab/livekit.yaml') 'rtc'
Start-LabProcess 18146 $python @('-m','uvicorn','app.meeting_lab:app','--host','127.0.0.1','--port','18146','--no-access-log') 'api'
