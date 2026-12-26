param(
    [string]$ArduinoCli,
    [string]$SecretsDirectory = (Join-Path $env:LOCALAPPDATA 'ArduinoSecrets\NewYearPatterns'),
    [string]$BuildDirectory = (Join-Path $env:LOCALAPPDATA 'ArduinoBuilds\NewYearPatterns'),
    [ValidatePattern('^COM[0-9]+$')]
    [string]$Port
)

$ErrorActionPreference = 'Stop'

function Assert-OutsideGit([string]$Directory) {
    $ancestor = [IO.Path]::GetFullPath($Directory)
    while ($ancestor) {
        if (Test-Path -LiteralPath (Join-Path $ancestor '.git')) {
            throw 'Secrets and firmware output must be outside every Git working tree.'
        }
        $ancestor = Split-Path -Parent $ancestor
    }
}

$SecretsDirectory = [IO.Path]::GetFullPath($SecretsDirectory)
$BuildDirectory = [IO.Path]::GetFullPath($BuildDirectory)
Assert-OutsideGit $SecretsDirectory
Assert-OutsideGit $BuildDirectory
if (-not (Test-Path -LiteralPath (Join-Path $SecretsDirectory 'arduino_secrets.h'))) {
    throw 'Create the private arduino_secrets.h using arduino_secrets.example.h. See README.md.'
}
if (-not $ArduinoCli) {
    $command = Get-Command arduino-cli -ErrorAction SilentlyContinue
    if ($command) {
        $ArduinoCli = $command.Source
    } else {
        $ArduinoCli = Join-Path $env:LOCALAPPDATA 'Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe'
    }
}
if (-not (Test-Path -LiteralPath $ArduinoCli)) {
    throw 'Arduino CLI not found. Supply -ArduinoCli with its installed path.'
}

$fqbn = 'esp32:esp32:XIAO_ESP32C6'
& $ArduinoCli compile --fqbn $fqbn --build-path $BuildDirectory `
    --build-property "compiler.cpp.extra_flags=`"-I$SecretsDirectory`"" $PSScriptRoot
if ($LASTEXITCODE -ne 0) { throw 'Arduino compile failed; no upload attempted.' }
if ($Port) {
    & $ArduinoCli upload --fqbn $fqbn --port $Port --input-dir $BuildDirectory $PSScriptRoot
    if ($LASTEXITCODE -ne 0) { throw 'Wired upload failed.' }
}
Write-Host "Firmware output (keep private): $BuildDirectory"
