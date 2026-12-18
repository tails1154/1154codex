$ErrorActionPreference = 'Stop'

$repo = 'tails1154/1154codex'
$apiUrl = "https://api.github.com/repos/$repo/releases/latest"
$assetName = '1154codex-x86_64-pc-windows-gnu.zip'
$installDir = if ($env:INSTALL_DIR) { $env:INSTALL_DIR } else { Join-Path $HOME '.local\bin' }
$dataDir = Join-Path $HOME '.1154codex'
$tempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("1154codex-" + [guid]::NewGuid().ToString('N'))

# A 32-bit PowerShell process on 64-bit Windows can report its process
# architecture instead of the OS architecture. Use the OS bitness and the
# WOW64 environment marker so the installer works from either PowerShell.
$isX64 = [Environment]::Is64BitOperatingSystem -and (
    $env:PROCESSOR_ARCHITEW6432 -eq 'AMD64' -or
    $env:PROCESSOR_ARCHITECTURE -eq 'AMD64' -or
    [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString() -eq 'X64'
)
if (-not $isX64) {
    throw '1154codex currently provides a Windows x64 release asset; run this installer on 64-bit Intel/AMD Windows.'
}

try {
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    $headers = @{ Accept = 'application/vnd.github+json'; 'User-Agent' = '1154codex-installer' }
    $release = Invoke-RestMethod -Uri $apiUrl -Headers $headers
    $asset = @($release.assets) | Where-Object { $_.name -eq $assetName } | Select-Object -First 1
    if (-not $asset) {
        throw "The latest release does not contain $assetName."
    }

    $archive = Join-Path $tempDir $assetName
    Invoke-WebRequest -Uri $asset.browser_download_url -Headers $headers -OutFile $archive
    $extractDir = Join-Path $tempDir 'extract'
    Expand-Archive -Path $archive -DestinationPath $extractDir -Force
    $binary = Get-ChildItem -Path $extractDir -Filter '1154codex*.exe' -File -Recurse | Select-Object -First 1
    if (-not $binary) {
        throw 'The release archive did not contain a 1154codex executable.'
    }

    New-Item -ItemType Directory -Path $installDir -Force | Out-Null
    New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
    Copy-Item -Path $binary.FullName -Destination (Join-Path $installDir '1154codex.exe') -Force
    Write-Host "Installed 1154codex $($release.tag_name) to $installDir\1154codex.exe"
    if (-not (($env:Path -split ';') -contains $installDir)) {
        Write-Host "Add $installDir to your user PATH, or invoke the binary by its full path."
    }
}
finally {
    if (Test-Path $tempDir) {
        Remove-Item -Path $tempDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
