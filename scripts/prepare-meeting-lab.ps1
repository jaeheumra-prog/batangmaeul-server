# Run in a linked checkout dedicated to this experiment.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (Test-Path .env) {
    $config = Get-Content -Raw .env | ConvertFrom-StringData
    if ($config.APP_ENV -ne 'meeting-lab') {throw 'Use a dedicated meeting lab checkout'}
} else {
    function New-LabSecret { [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)) }
    @('APP_ENV=meeting-lab','POSTGRES_DB=elf_meeting_lab','POSTGRES_USER=elf_lab',
      "POSTGRES_PASSWORD=$(New-LabSecret)",'DB_HOST=127.0.0.1','DB_PORT=55473',
      "JWT_SECRET=$(New-LabSecret)",'LIVEKIT_KEY=elfmeetinglab',"LIVEKIT_SECRET=$(New-LabSecret)") | Set-Content .env -Encoding ascii
}
New-Item -ItemType Directory .lab -Force | Out-Null
if (!(Test-Path .lab/venv/Scripts/python.exe)) {
    uv venv --python 3.11 .lab/venv
    if ($LASTEXITCODE) {throw 'Virtual environment setup failed'}
}
uv pip install --python .lab/venv/Scripts/python.exe -r requirements.txt playwright==1.66.0
if ($LASTEXITCODE) {throw 'Dependency installation failed'}
function Get-PinnedFile($url, $file, $digest) {
    if (!(Test-Path $file)) {Invoke-WebRequest $url -OutFile $file}
    if ((Get-FileHash $file).Hash -ne $digest) {throw "Unexpected digest for $file"}
}
Get-PinnedFile 'https://github.com/livekit/livekit/releases/download/v1.14.0/livekit_1.14.0_windows_amd64.zip' '.lab/livekit_1.14.0_windows_amd64.zip' '9CB9013805B0F44DC03407661A966880DECC49B360C62D140357AB6B09842D1E'
if (!(Test-Path .lab/livekit/livekit-server.exe)) {Expand-Archive .lab/livekit_1.14.0_windows_amd64.zip .lab/livekit}
Get-PinnedFile 'https://cdn.jsdelivr.net/npm/livekit-client@2.26.3/dist/livekit-client.umd.min.js' '.lab/livekit-client.js' 'C11B0602FADBFBF3398253108D4116D832D2993D756D2A597A20C82054647201'
