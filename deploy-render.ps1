<#
.SYNOPSIS
  Regenerates the loan HTML and deploys ONLY this folder to GitHub → Render.

  Repo: https://github.com/naveen24-personal/loan.git

.EXAMPLE
  cd loan_logs
  .\deploy-render.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$RepoUrl = "https://github.com/naveen24-personal/loan.git"
$ConfigPath = Join-Path $Root "deploy.config.json"

Write-Host "Generating loan report..." -ForegroundColor Cyan
python (Join-Path $Root "generate_report.py")
if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) {
  throw "generate_report.py failed"
}

if (-not (Test-Path (Join-Path $Root "index.html"))) {
  throw "index.html missing after generate"
}

# Separate git repo for loan_logs only (does not touch parent IT workspace remotes)
$gitDir = Join-Path $Root ".git"
if (-not (Test-Path $gitDir)) {
  Write-Host "Initializing local git repo for loan_logs only..." -ForegroundColor Cyan
  Push-Location $Root
  try {
    git init -b main
    git remote add origin $RepoUrl
  }
  finally {
    Pop-Location
  }
}

Push-Location $Root
try {
  $remote = (git remote get-url origin 2>$null)
  if (-not $remote) {
    git remote add origin $RepoUrl
  }
  elseif ($remote -ne $RepoUrl) {
    git remote set-url origin $RepoUrl
  }

  git add index.html loan_report.html generate_report.py render.yaml .gitignore deploy-render.ps1
  if (Test-Path "deploy.config.example.json") {
    git add deploy.config.example.json
  }

  $status = git status --porcelain
  if ($status) {
    git commit -m "Update loan payment report"
  }
  else {
    Write-Host "No file changes to commit." -ForegroundColor Yellow
  }

  Write-Host "Pushing ONLY loan_logs to $RepoUrl ..." -ForegroundColor Cyan
  git push -u origin main --force
  if ($LASTEXITCODE -ne 0) {
    throw "git push failed. Sign in as naveen24-personal, then re-run .\deploy-render.ps1"
  }
  Write-Host "Push complete." -ForegroundColor Green
}
finally {
  Pop-Location
}

$siteUrl = $null
if (Test-Path $ConfigPath) {
  $config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
  $siteUrl = [string]$config.RENDER_SITE_URL
  $hook = [string]$config.RENDER_DEPLOY_HOOK
  if (-not [string]::IsNullOrWhiteSpace($hook) -and $hook -notlike "*paste*") {
    Write-Host "Triggering Render deploy hook..." -ForegroundColor Cyan
    Invoke-RestMethod -Uri $hook -Method Post -TimeoutSec 120 | Out-Null
  }
}

if (-not [string]::IsNullOrWhiteSpace($siteUrl) -and $siteUrl -notlike "*your-service*") {
  Write-Host ("Loan report: {0}" -f $siteUrl.TrimEnd("/"))
}
else {
  Write-Host ""
  Write-Host "Render setup (one-time):" -ForegroundColor Yellow
  Write-Host "  1. render.com -> New -> Static Site"
  Write-Host "  2. Connect naveen24-personal/loan"
  Write-Host "  3. Branch: main | Build: echo Ready | Publish: ."
  Write-Host "  4. Site URL opens the report (index.html)"
}
