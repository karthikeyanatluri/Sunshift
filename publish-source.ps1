# Run in your own PowerShell after signing into the GitHub repository owner.
# Clone the existing main branch first, preserving the repository history.
$ErrorActionPreference = 'Stop'
$source = $PSScriptRoot
$repoUrl = 'https://github.com/karthikeyanatluri/Sunshift.git'
$target = Join-Path $env:TEMP ('sunshift-publish-' + [guid]::NewGuid().ToString('N'))
git clone --branch main $repoUrl $target
if ($LASTEXITCODE -ne 0) { throw 'Git clone failed. Check your GitHub sign-in.' }

# Allowlist only code, public assets, deployment configuration and the trained
# public-data model. No local site JSON, private readings, original CSVs or venv.
$roots = @('.gitignore','.dockerignore','Dockerfile','render.yaml','README.md','index.html',
  '.github/workflows/pages.yml',
  'build-release.cmd','start-sunshift.cmd','start-sunshift-lan.cmd','restart-sunshift.cmd',
  'backend/app','backend/tests','backend/train.py','backend/profile_training.py',
  'backend/release_check.py','backend/serve.py','backend/requirements.txt',
  'frontend/src','frontend/tests','frontend/public','frontend/package.json',
  'frontend/package-lock.json','frontend/index.html','frontend/vite.config.js',
  'deployment/fetch_opsd.py','deployment/seed_demo.py','deployment/demo_site.json',
  'deployment/requirements.txt','deployment/quantiles-national.joblib','publish-source.ps1')
foreach ($relative in $roots) {
    $entry = Get-Item -LiteralPath (Join-Path $source $relative)
    $files = if ($entry.PSIsContainer) { Get-ChildItem -LiteralPath $entry.FullName -File -Recurse | Where-Object { $_.FullName -notmatch '[\\/]__pycache__[\\/]' -and $_.Extension -ne '.pyc' -and $_.Name -notlike '.env*' } } else { @($entry) }
    foreach ($file in $files) {
        $rel = $file.FullName.Substring($source.Length).TrimStart([char[]]@('\','/'))
        $dest = Join-Path $target $rel
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest)) | Out-Null
        Copy-Item -LiteralPath $file.FullName -Destination $dest -Force
    }
}
Push-Location -LiteralPath $target
try {
    git add --all
    if ($LASTEXITCODE -ne 0) { throw 'Git add failed.' }
    git diff --cached --stat
    git diff --cached --name-only
    $approval = Read-Host 'Review the staged filenames above. Type PUSH to publish to the public Sunshift repository'
    if ($approval -cne 'PUSH') { Write-Host "Not pushed. Staged copy: $target"; return }
    git commit -m 'Publish SunShift working MVP and read-only demo deployment'
    if ($LASTEXITCODE -ne 0) { throw 'Git commit failed.' }
    git push origin main
    if ($LASTEXITCODE -ne 0) { throw 'Git push failed. Sign in as the owner and try again from the staged copy.' }
    Write-Host "Published: https://github.com/karthikeyanatluri/Sunshift"
} finally { Pop-Location }
