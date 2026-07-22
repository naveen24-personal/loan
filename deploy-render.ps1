<#
.SYNOPSIS
  Thin wrapper — prefer: python deploy.py

.EXAMPLE
  .\deploy-render.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python .\deploy.py
if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) {
  exit $LASTEXITCODE
}
