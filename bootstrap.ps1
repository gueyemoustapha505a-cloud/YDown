#Requires -Version 5.1
<#
.SYNOPSIS
    Telecharge et lance YDown (YDown.exe). Concu pour un Windows fraichement installe.

.DESCRIPTION
    Ce script est appele par la one-liner :
        irm https://raw.githubusercontent.com/gueyemoustapha505a-cloud/YDown/main/bootstrap.ps1 | iex

    Il telecharge la derniere release, verifie son empreinte SHA-256,
    retire le "Mark of the Web", puis lance l'application.
#>

[CmdletBinding()]
param(
    [string]$Repo = 'gueyemoustapha505a-cloud/YDown',
    [switch]$Force,
    [switch]$NoLaunch
)

$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'

try {
    $current = [Net.ServicePointManager]::SecurityProtocol
    if ($current -notmatch 'Tls12') {
        [Net.ServicePointManager]::SecurityProtocol = $current -bor 3072
    }
} catch {}

$exeName    = 'YDown.exe'
$baseUrl    = "https://github.com/$Repo/releases/latest/download"
$exeUrl     = "$baseUrl/$exeName"
$jsonUrl    = "$baseUrl/latest.json"

$installDir = Join-Path $env:LOCALAPPDATA 'Programs\YDown'
$exePath    = Join-Path $installDir $exeName

function Write-Step  { param($m) Write-Host "==> $m" -ForegroundColor Cyan }
function Write-Ok    { param($m) Write-Host "    $m" -ForegroundColor Green }
function Write-Warn2 { param($m) Write-Host "    $m" -ForegroundColor Yellow }

Write-Host ''
Write-Host '  YDown - installation' -ForegroundColor White
Write-Host '  --------------------' -ForegroundColor DarkGray
Write-Host ''

$expectedHash = $null
try {
    $manifest     = Invoke-RestMethod -Uri $jsonUrl -UseBasicParsing -ErrorAction Stop
    $expectedHash = "$($manifest.sha256)".ToLower()
    Write-Ok "Manifeste detecte : version $($manifest.version)"
} catch {
    Write-Warn2 'Manifeste introuvable, verification SHA-256 ignoree.'
}

$alreadyThere = $false
if ((Test-Path -LiteralPath $exePath) -and -not $Force) {
    if ($expectedHash) {
        $local = (Get-FileHash -LiteralPath $exePath -Algorithm SHA256).Hash.ToLower()
        $alreadyThere = ($local -eq $expectedHash)
    }
    if ($alreadyThere) {
        Write-Ok 'Deja installe et a jour, telechargement ignore.'
    }
}

if (-not $alreadyThere) {
    Write-Step 'Telechargement...'
    if (-not (Test-Path -LiteralPath $installDir)) {
        New-Item -ItemType Directory -Path $installDir -Force | Out-Null
    }

    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("YDown." + [Guid]::NewGuid().ToString('N') + '.exe')
    try {
        try {
            Invoke-WebRequest -Uri $exeUrl -OutFile $tmp -UseBasicParsing -ErrorAction Stop
        } catch {
            Write-Warn2 "Invoke-WebRequest a echoue ($($_.Exception.Message)), essai via WebClient..."
            (New-Object Net.WebClient).DownloadFile($exeUrl, $tmp)
        }

        $size = (Get-Item -LiteralPath $tmp).Length
        if ($size -lt 1MB) {
            throw "Fichier recu trop petit ($size octets). L'URL est-elle correcte ?"
        }
        Write-Ok ("{0:N1} Mo telecharges" -f ($size / 1MB))

        if ($expectedHash) {
            $got = (Get-FileHash -LiteralPath $tmp -Algorithm SHA256).Hash.ToLower()
            if ($got -ne $expectedHash) {
                throw 'Empreinte SHA-256 non conforme. Telechargement corrompu ou attaque MITM.'
            }
            Write-Ok 'Empreinte SHA-256 valide.'
        }

        Move-Item -LiteralPath $tmp -Destination $exePath -Force
    } catch {
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
        Write-Host ''
        Write-Host "  ECHEC : $($_.Exception.Message)" -ForegroundColor Red
        Write-Host ''
        throw
    }
}

try { Unblock-File -LiteralPath $exePath -ErrorAction SilentlyContinue } catch {}

try {
    $shell = New-Object -ComObject WScript.Shell
    $lnk   = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'YDown.lnk'))
    $lnk.TargetPath       = $exePath
    $lnk.WorkingDirectory = $installDir
    $lnk.IconLocation     = "$exePath,0"
    $lnk.Save()
} catch {}

Write-Host ''
Write-Host "    Installe dans : $installDir" -ForegroundColor DarkGray
Write-Host "    Relancer sans re-telecharger : & '$exePath'" -ForegroundColor DarkGray
Write-Host ''

if ($NoLaunch) {
    Write-Ok 'Lancement ignore (-NoLaunch).'
} else {
    Write-Step 'Lancement...'
    Start-Process -FilePath $exePath
}
