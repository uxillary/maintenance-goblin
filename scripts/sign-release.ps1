param([string]$Path = "$PSScriptRoot/../dist/MaintenanceGoblin.exe")
$ErrorActionPreference = 'Stop'
if (!$env:SIGNING_PFX_BASE64 -or !$env:SIGNING_PFX_PASSWORD -or !$env:SIGNING_THUMBPRINT) {
    throw 'Production signing credentials and expected signer thumbprint are required.'
}
$pfxPath = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName() + '.pfx')
$certificate = $null
try {
    [IO.File]::WriteAllBytes($pfxPath, [Convert]::FromBase64String($env:SIGNING_PFX_BASE64))
    $password = ConvertTo-SecureString $env:SIGNING_PFX_PASSWORD -AsPlainText -Force
    # Inspect before importing: never replace or later remove an owner's certificate.
    $pfxData = Get-PfxData -FilePath $pfxPath -Password $password
    $signers = @($pfxData.EndEntityCertificates)
    if ($signers.Count -ne 1 -or $signers[0].Thumbprint -ne $env:SIGNING_THUMBPRINT) {
        throw 'PFX must contain exactly the expected signing certificate.'
    }
    if (Test-Path -LiteralPath "Cert:\CurrentUser\My\$($env:SIGNING_THUMBPRINT)") {
        throw 'Signing certificate already exists. Use a clean disposable signing runner; existing credentials were left unchanged.'
    }
    $certificate = Import-PfxCertificate -FilePath $pfxPath -CertStoreLocation Cert:\CurrentUser\My -Password $password
    if (!$certificate.HasPrivateKey -or $certificate.Thumbprint -ne $env:SIGNING_THUMBPRINT) {
        throw 'Signing certificate does not match the expected publisher.'
    }
    Set-AuthenticodeSignature -FilePath $Path -Certificate $certificate -HashAlgorithm SHA256 -TimestampServer 'http://timestamp.digicert.com' | Out-Null
    & "$PSScriptRoot/verify-release.ps1" -Path $Path
} finally {
    Remove-Item -LiteralPath $pfxPath -Force -ErrorAction SilentlyContinue
    if ($certificate) { Remove-Item -LiteralPath "Cert:\CurrentUser\My\$($certificate.Thumbprint)" -Force -ErrorAction SilentlyContinue }
}
