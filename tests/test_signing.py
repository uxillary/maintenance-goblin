"""Execute the production signing scripts with mocked certificate cmdlets only."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = shutil.which('pwsh') or shutil.which('powershell')


@unittest.skipUnless(os.name == 'nt' and POWERSHELL, 'Windows PowerShell required')
class SigningSafetyTests(unittest.TestCase):
    def run_signer(self, *, pfx_matches=True, existing=False, timestamp=True, missing_credentials=False, fail_sign=False):
        # These dummy strings are not credentials. No certificate-provider cmdlet runs.
        script = ROOT / 'scripts' / 'sign-release.ps1'
        harness = r'''
$events = [Collections.Generic.List[string]]::new()
function Get-PfxData {
    param($FilePath, $Password)
    $events.Add('inspect')
    [pscustomobject]@{EndEntityCertificates=@([pscustomobject]@{Thumbprint='PFX_SIGNER'})}
}
function Test-Path { param($LiteralPath) return EXISTING }
function Import-PfxCertificate {
    param($FilePath, $CertStoreLocation, $Password)
    $events.Add('import')
    [pscustomobject]@{HasPrivateKey=$true;Thumbprint='TEST-SIGNER'}
}
function Set-AuthenticodeSignature {
    param($FilePath, $Certificate, $HashAlgorithm, $TimestampServer)
    $events.Add('sign')
    SIGN_ACTION
}
function Get-AuthenticodeSignature {
    param($LiteralPath)
    $events.Add('verify')
    [pscustomobject]@{Status='Valid';SignerCertificate=[pscustomobject]@{Thumbprint='TEST-SIGNER'};TimeStamperCertificate=TIMESTAMP}
}
function Remove-Item {
    param($LiteralPath, [switch]$Force, $ErrorAction)
    if ($LiteralPath.StartsWith('Cert:')) { $events.Add('remove-certificate') }
    else { Microsoft.PowerShell.Management\Remove-Item -LiteralPath $LiteralPath -Force -ErrorAction SilentlyContinue }
}
$failure = $null
try { & 'SIGN_SCRIPT' -Path 'unused-test-artifact.exe' } catch { $failure = $_.Exception.Message }
[pscustomobject]@{events=@($events.ToArray());failure=$failure} | ConvertTo-Json -Compress
'''
        harness = (harness.replace('PFX_SIGNER','TEST-SIGNER' if pfx_matches else 'OTHER-SIGNER')
                   .replace('EXISTING','$true' if existing else '$false')
                   .replace('TIMESTAMP',"'present'" if timestamp else '$null')
                   .replace('SIGN_ACTION',"throw 'Signing unavailable'" if fail_sign else '')
                   .replace('SIGN_SCRIPT',str(script).replace("'","''")))
        environment = dict(os.environ, SIGNING_PFX_BASE64='dGVzdA==', SIGNING_PFX_PASSWORD='dummy',
                           SIGNING_THUMBPRINT='' if missing_credentials else 'TEST-SIGNER')
        result = subprocess.run([POWERSHELL,'-NoProfile','-NonInteractive','-Command',harness],
                                capture_output=True,text=True,env=environment,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads(result.stdout)

    def test_existing_certificate_is_never_imported_or_removed(self):
        result = self.run_signer(existing=True)
        self.assertIn('existing credentials were left unchanged',result['failure'])
        self.assertEqual(result['events'],['inspect'])

    def test_mismatched_pfx_is_rejected_before_certificate_store_changes(self):
        result = self.run_signer(pfx_matches=False)
        self.assertIn('expected signing certificate',result['failure'])
        self.assertEqual(result['events'],['inspect'])

    def test_missing_credentials_fail_before_inspecting_or_importing(self):
        result = self.run_signer(missing_credentials=True)
        self.assertIn('credentials',result['failure'])
        self.assertEqual(result['events'],[])

    def test_new_certificate_is_verified_then_removed(self):
        result = self.run_signer()
        self.assertIsNone(result['failure'])
        self.assertEqual(result['events'],['inspect','import','sign','verify','remove-certificate'])

    def test_missing_timestamp_and_failed_signing_block_and_cleanup(self):
        for options in ({'timestamp':False},{'fail_sign':True}):
            with self.subTest(options=options):
                result = self.run_signer(**options)
                self.assertTrue(result['failure'])
                self.assertEqual(result['events'][-1],'remove-certificate')


if __name__ == '__main__':
    unittest.main()
