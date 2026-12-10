# Read-only; hash and signer must be independently trusted.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Installer,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedSha256,
    [ValidatePattern('^[0-9a-fA-F]{40}$')][string]$ExpectedSignerThumbprint,
    [switch]$ReviewUnsigned
)
$ErrorActionPreference='Stop'
$f=Get-Item -LiteralPath $Installer -Force
if($f.PSProvider.Name -ne 'FileSystem' -or $f.PSIsContainer){throw 'Expected regular installer file'}
for($i=$f;$i;){
    if($i.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Expected regular installer file; no reparse points'}
    if($i -is [IO.FileInfo]){$i=$i.Directory}else{$i=$i.Parent}
}
$actual=(Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash
if($actual -ne $ExpectedSha256){throw 'SHA-256 mismatch; do not install'}
$s=Get-AuthenticodeSignature -LiteralPath $f.FullName
if($s.Status -ne 'Valid'){
    if(!$ReviewUnsigned -or $s.Status -ne 'NotSigned'){throw ('Authenticode verification failed: '+$s.Status)}
}elseif(!$ExpectedSignerThumbprint -or $s.SignerCertificate.Thumbprint -ne $ExpectedSignerThumbprint){
    throw 'Trusted signer thumbprint required and must match'
}
if($s.Status -eq 'Valid' -and !$ReviewUnsigned -and !$s.TimeStamperCertificate){throw 'Timestamp required for release acceptance'}
if((Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash -ne $actual){throw 'File changed during verification'}
[pscustomobject]@{SHA256=$actual;Bytes=$f.Length;Authenticode=[string]$s.Status;AuthenticodeAndHashVerified=($s.Status -eq 'Valid' -and !$ReviewUnsigned);Executed=$false}
