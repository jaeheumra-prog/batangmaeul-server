param(
    [string]$KeyPath = "$env:USERPROFILE/Downloads/LightsailDefaultKey-eu-north-1.pem"
)

$ErrorActionPreference = 'Stop'
$server = 'ubuntu@13.51.242.46'
$sshOptions = @('-i', $KeyPath, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes')
$release = [guid]::NewGuid().ToString('N')
$archive = Join-Path ([IO.Path]::GetTempPath()) "elf-$release.tar.gz"
Push-Location $PSScriptRoot
try {
    tar -czf $archive --exclude=__pycache__ --exclude=*.pyc app migrations Dockerfile .dockerignore alembic.ini requirements.txt compose.deploy.yaml
    if ($LASTEXITCODE) { throw 'Source archive failed' }
    scp @sshOptions $archive "${server}:elf-$release.tar.gz"
    if ($LASTEXITCODE) { throw 'Upload failed' }

    # Each release gets a fresh source tree. Compose keeps the same DB and parcel volumes.
    $remote = @'
set -eu
cd "$HOME/elf-server"
exec 9>.deploy.lock
flock -n 9 || { echo "Another deployment is running"; exit 1; }
umask 077
release="releases/RELEASE_ID"
mkdir -p "$release"
tar -xzf "$HOME/elf-RELEASE_ID.tar.gz" -C "$release"
chmod -R a+rX "$release/app" "$release/migrations"
chmod a+r "$release/alembic.ini"
sudo docker compose --env-file .env -p elf-deploy -f "$release/compose.deploy.yaml" up -d --build --wait
curl -fsS http://127.0.0.1:18080/health/db
ln -sfn "$release" current
rm -- "$HOME/elf-RELEASE_ID.tar.gz"
'@
    $remote.Replace('RELEASE_ID', $release) | ssh @sshOptions $server "tr -d '\r' | bash -se"
    if ($LASTEXITCODE) { throw 'Remote deployment failed' }
} finally {
    Pop-Location
    if (Test-Path -LiteralPath $archive) { Remove-Item -LiteralPath $archive }
}
