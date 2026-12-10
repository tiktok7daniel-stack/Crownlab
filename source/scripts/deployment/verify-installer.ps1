# Read-only; hash must come from an independently trusted release channel.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Installer,[Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedSha256,[ValidatePattern('^[0-9a-fA-F]{40},[switch]$ReviewUnsigned)
$ErrorActionPreference='Stop'
$f=Get-Item -LiteralPath $Installer
if($f.PSProvider.Name -ne 'FileSystem' -or $f.PSIsContainer -or ($f.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Expected regular installer file'}
$actual=(Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash
if($actual -ne $ExpectedSha256){throw 'SHA-256 mismatch; do not install'}
$s=Get-AuthenticodeSignature -LiteralPath $f.FullName
if($s.Status -ne 'Valid'){
    if(!$ReviewUnsigned -or $s.Status -ne 'NotSigned'){throw ('Authenticode verification failed: '+$s.Status)}
} elseif(!$ExpectedSignerThumbprint -or $s.SignerCertificate.Thumbprint -ne ($ExpectedSignerThumbprint -replace '\s','')){
    throw 'Trusted signer thumbprint required and must match'
}
if($s.Status -eq 'Valid' -and !$ReviewUnsigned -and !$s.TimeStamperCertificate){throw 'Timestamp required for release acceptance'}
if((Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash -ne $actual){throw 'File changed during verification'}
[pscustomobject]@{SHA256=$actual;Bytes=$f.Length;Authenticode=[string]$s.Status;AuthenticodeAndHashVerified=($s.Status -eq 'Valid' -and !$ReviewUnsigned);Executed=$false}
)][string]$ExpectedSignerThumbprint,[switch]$ReviewUnsigned)
$ErrorActionPreference='Stop'
$f=Get-Item -LiteralPath $Installer
if($f.PSIsContainer -or ($f.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Expected regular installer file'}
$actual=(Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash
if($actual -ne $ExpectedSha256){throw 'SHA-256 mismatch; do not install'}
$s=Get-AuthenticodeSignature -LiteralPath $f.FullName
if($s.Status -ne 'Valid'){
    if(!$ReviewUnsigned -or $s.Status -ne 'NotSigned'){throw ('Authenticode verification failed: '+$s.Status)}
} elseif(!$ExpectedSignerThumbprint -or $s.SignerCertificate.Thumbprint -ne ($ExpectedSignerThumbprint -replace '\s','')){
    throw 'Trusted signer thumbprint required and must match'
}
[pscustomobject]@{SHA256=$actual;Bytes=$f.Length;Authenticode=[string]$s.Status;AuthenticodeAndHashVerified=($s.Status -eq 'Valid' -and !$ReviewUnsigned);Executed=$false}
