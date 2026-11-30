param([string]$Path = "$PSScriptRoot/../dist/MaintenanceGoblin.exe")
$ErrorActionPreference = 'Stop'
if (!$env:SIGNING_THUMBPRINT) { throw 'Expected signer thumbprint is required.' }
$signature = Get-AuthenticodeSignature -LiteralPath $Path
if ($signature.Status -ne 'Valid' -or !$signature.SignerCertificate -or
    $signature.SignerCertificate.Thumbprint -ne $env:SIGNING_THUMBPRINT -or
    !$signature.TimeStamperCertificate) {
    throw 'Release requires a valid, timestamped Authenticode signature from the expected signer.'
}
