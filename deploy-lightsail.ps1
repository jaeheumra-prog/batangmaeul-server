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
    tar -czf $archive --exclude=__pycache__ --exclude=*.pyc app migrations meeting_lab Dockerfile .dockerignore alembic.ini requirements.txt compose.deploy.yaml livekit.deploy.yaml meeting-rtc.nginx.conf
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
chmod a+r "$release/alembic.ini" "$release/livekit.deploy.yaml"
chmod -R a+rX "$release/meeting_lab"
if ! grep -q '^LIVEKIT_KEY=' .env && ! grep -q '^LIVEKIT_SECRET=' .env; then
    printf '\nLIVEKIT_KEY=elfmeeting\nLIVEKIT_SECRET=%s\n' "$(openssl rand -hex 32)" >> .env
fi
sudo docker compose --env-file .env -p elf-deploy -f "$release/compose.deploy.yaml" up -d --build --wait
curl -fsS http://127.0.0.1:18080/health/db
curl -fsS http://127.0.0.1:18080/meeting/ -o /dev/null
sudo install -m 644 "$release/meeting-rtc.nginx.conf" /etc/nginx/snippets/elf-meeting-rtc.conf
site=/etc/nginx/sites-available/elf-server-dev
if ! sudo grep -q 'include /etc/nginx/snippets/elf-meeting-rtc.conf;' "$site"; then
    sudo cp -p "$site" "$release/nginx-before-meetings.conf"
    sudo sed -i '/listen 443 ssl;/a\    include /etc/nginx/snippets/elf-meeting-rtc.conf;' "$site"
fi
sudo nginx -t
sudo systemctl reload nginx
ln -sfn "$release" current
rm -- "$HOME/elf-RELEASE_ID.tar.gz"
'@
    $remote.Replace('RELEASE_ID', $release) | ssh @sshOptions $server "tr -d '\r' | bash -se"
    if ($LASTEXITCODE) { throw 'Remote deployment failed' }
} finally {
    Pop-Location
    if (Test-Path -LiteralPath $archive) { Remove-Item -LiteralPath $archive }
}
