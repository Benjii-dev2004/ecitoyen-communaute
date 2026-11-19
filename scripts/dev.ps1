param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('setup','infra','init','seed','admin','totp','backend','worker','beat','frontend','contract','test-backend','test-frontend','e2e','stop-infra')]
    [string]$Action
)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$linuxDirectory = (& wsl -d Ubuntu -- wslpath -u $projectDirectory.Replace('\', '/'))
$linuxDirectory = ([string]$linuxDirectory).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Impossible de localiser le projet dans Ubuntu WSL.' }
if ($Action -in @('infra','stop-infra')) {
    & wsl -d Ubuntu -u root -- bash "$linuxDirectory/scripts/dev.sh" $Action
} else {
    & wsl -d Ubuntu -- bash "$linuxDirectory/scripts/dev.sh" $Action
}
exit $LASTEXITCODE
