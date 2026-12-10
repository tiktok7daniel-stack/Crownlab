# Diagnostic-only contact sheets from the browser fixture screenshots.
# Full PNGs and diffs remain in the normal test artifact; this prints a few small
# JPEG comparisons to the job log so a reviewer can still inspect layout when
# GitHub cannot retain the artifact. Never run this against a live app or user data.
param(
    [Parameter(Mandatory=$true)][string]$Baseline,
    [Parameter(Mandatory=$true)][string]$Candidate
)
$ErrorActionPreference = 'Stop'
if (!(Test-Path -LiteralPath $Baseline) -or !(Test-Path -LiteralPath $Candidate)) {
    Write-Output 'No visual fixture evidence was produced.'
    exit 0
}
Add-Type -AssemblyName System.Drawing
foreach ($name in @('play-850','decks-850','matches-850','setup-850')) {
    $left = Join-Path $Baseline "$name.png"
    $right = Get-ChildItem -LiteralPath $Candidate -Recurse -File -Filter "$name-actual.png" | Select-Object -First 1
    if (!(Test-Path -LiteralPath $left) -or !$right) { continue }
    $a = $null; $b = $null; $canvas = $null; $g = $null; $font = $null; $stream = $null
    try {
        $a = [System.Drawing.Image]::FromFile($left)
        $b = [System.Drawing.Image]::FromFile($right.FullName)
        $canvas = [System.Drawing.Bitmap]::new(850, 478)
        $g = [System.Drawing.Graphics]::FromImage($canvas)
        $g.Clear([System.Drawing.Color]::White)
        $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $font = [System.Drawing.Font]::new('Arial', 11)
        $g.DrawString("Phase I - $name", $font, [System.Drawing.Brushes]::Black, 8, 4)
        $g.DrawString("Phase II - $name", $font, [System.Drawing.Brushes]::Black, 433, 4)
        $g.DrawImage($a, [System.Drawing.Rectangle]::new(0, 28, 425, 450))
        $g.DrawImage($b, [System.Drawing.Rectangle]::new(425, 28, 425, 450))
        $stream = [System.IO.MemoryStream]::new()
        $canvas.Save($stream, [System.Drawing.Imaging.ImageFormat]::Jpeg)
        $encoded = [Convert]::ToBase64String($stream.ToArray())
        # Bound diagnostic output, not a substitute artifact repository.
        if ($encoded.Length -gt 150000) { Write-Warning "Thumbnail $name too large"; continue }
        Write-Output "UI_REVIEW_THUMBNAIL_BEGIN $name"
        for ($offset=0; $offset -lt $encoded.Length; $offset+=2000) {
            $length=[Math]::Min(2000,$encoded.Length-$offset)
            Write-Output ("UI_REVIEW_THUMBNAIL_CHUNK " + $encoded.Substring($offset,$length))
        }
        Write-Output "UI_REVIEW_THUMBNAIL_END $name"
    } finally {
        foreach ($resource in @($g,$font,$canvas,$a,$b,$stream)) { if ($null -ne $resource) { $resource.Dispose() } }
    }
}
