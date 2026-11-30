param(
    [ValidateSet('Start', 'Stop')][string]$Action = 'Start',
    [string]$CondaExecutable = 'conda',
    [string]$DataRoot
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$configFile = Join-Path $project '.env'
$config = @{}
if (Test-Path -LiteralPath $configFile) {
    $config = Get-Content -LiteralPath $configFile -Encoding UTF8 -Raw | ConvertFrom-StringData
}
if (-not $DataRoot) {
    $DataRoot = $config.REPAIR_NATIVE_DB_ROOT
}
if (-not $DataRoot) {
    $DataRoot = Join-Path $env:LOCALAPPDATA 'DormRepairNative'
}
$dataRoot = [IO.Path]::GetFullPath($DataRoot)
if ($dataRoot -match '[^\x20-\x7E]') {
    throw 'Choose an ASCII-only -DataRoot for the Windows PostgreSQL binaries and database.'
}
$pgEnvironment = Join-Path $dataRoot 'pg'
$pgBin = Join-Path $pgEnvironment 'Library/bin'
$pgData = Join-Path $dataRoot 'data'
$pgLog = Join-Path $dataRoot 'postgres.log'
$pgCtl = Join-Path $pgBin 'pg_ctl.exe'

if ($Action -eq 'Stop') {
    if (Test-Path -LiteralPath (Join-Path $pgData 'postmaster.pid')) {
        $env:Path = "$pgBin;$env:Path"
        & $pgCtl -D $pgData -m fast -w stop
        if ($LASTEXITCODE -ne 0) { throw 'Could not stop the dorm repair database.' }
    }
    exit
}

if (-not (Test-Path -LiteralPath $configFile)) {
    throw 'Copy .env.example to .env before starting the database.'
}
$password = $config.POSTGRES_PASSWORD
$port = [int]($config.REPAIR_DB_PORT)
if (-not $password -or $port -lt 1 -or $port -gt 65535) {
    throw 'Set POSTGRES_PASSWORD and a valid REPAIR_DB_PORT in .env.'
}

if (-not (Test-Path -LiteralPath $pgCtl)) {
    $savedEncoding = $env:PYTHONUTF8
    try {
        $env:PYTHONUTF8 = '1'
        & $CondaExecutable create -y --prefix $pgEnvironment --override-channels -c conda-forge 'postgresql=16.15' 'pgvector=0.8.6'
        if ($LASTEXITCODE -ne 0) { throw 'Conda could not install PostgreSQL and pgvector.' }
    }
    finally {
        $env:PYTHONUTF8 = $savedEncoding
    }
    if (-not (Test-Path -LiteralPath $pgCtl)) { throw "PostgreSQL binaries are missing from $pgBin." }
}
$env:Path = "$pgBin;$env:Path"

if (-not (Test-Path -LiteralPath (Join-Path $pgData 'PG_VERSION'))) {
    $passwordFile = Join-Path $dataRoot ([IO.Path]::GetRandomFileName())
    try {
        [IO.File]::WriteAllLines($passwordFile, @($password))
        & (Join-Path $pgBin 'initdb.exe') -D $pgData -U postgres -A scram-sha-256 "--pwfile=$passwordFile" --encoding=UTF8 --locale=C
        if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL initialization failed.' }
    }
    finally {
        if (Test-Path -LiteralPath $passwordFile) { Remove-Item -LiteralPath $passwordFile }
    }
}

& $pgCtl -D $pgData status | Out-Null
if ($LASTEXITCODE -ne 0) {
    & $pgCtl -D $pgData -l $pgLog -o "-h 127.0.0.1 -p $port" -w start
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL startup failed. See $pgLog." }
}

$savedPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $password
    $connection = @('-h', '127.0.0.1', '-p', "$port", '-U', 'postgres', '-w')
    foreach ($database in @('dorm_repair', 'dorm_repair_test')) {
        $exists = & (Join-Path $pgBin 'psql.exe') @connection -d postgres -tA -c "SELECT 1 FROM pg_database WHERE datname = '$database'"
        if ($LASTEXITCODE -ne 0) { throw 'Could not connect to PostgreSQL.' }
        if ($exists -ne '1') {
            & (Join-Path $pgBin 'createdb.exe') @connection $database
            if ($LASTEXITCODE -ne 0) { throw "Could not create the $database database." }
        }
    }
}
finally {
    $env:PGPASSWORD = $savedPassword
}
Write-Host "PostgreSQL and pgvector are ready on 127.0.0.1:$port."
