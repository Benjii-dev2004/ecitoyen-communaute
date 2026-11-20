param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('setup','infra','init','seed','admin','totp','import-quartiers','verify-ledger','backend','worker','beat','frontend','contract','test-backend','test-frontend','e2e','stop-infra')]
    [string]$Action,
    # import-quartiers : fichier CSV, puis --dry-run si besoin.
    [Parameter(ValueFromRemainingArguments=$true)]
    [string[]]$Rest = @()
)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$linuxDirectory = (& wsl -d Ubuntu -- wslpath -u $projectDirectory.Replace('\', '/'))
$linuxDirectory = ([string]$linuxDirectory).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Impossible de localiser le projet dans Ubuntu WSL.' }
if ($Action -in @('infra','stop-infra')) {
    & wsl -d Ubuntu -u root -- bash "$linuxDirectory/scripts/dev.sh" $Action
} else {
    $extra = @($Rest | ForEach-Object {
        if (Test-Path -LiteralPath $_ -PathType Leaf) {
            ([string](& wsl -d Ubuntu -- wslpath -u ((Resolve-Path -LiteralPath $_).Path.Replace('\', '/')))).Trim()
        } else { $_ }
    })
    & wsl -d Ubuntu -- bash "$linuxDirectory/scripts/dev.sh" $Action @extra
}
exit $LASTEXITCODE
