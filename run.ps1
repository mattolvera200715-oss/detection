param(
  [string]$ModelPath = "",
  [ValidateSet("basic","advanced","ultimate")]
  [string]$Edition = "ultimate",
  [switch]$TestOverlay
)

# Activate venv if present
$venvPython = Join-Path -Path ".venv" -ChildPath "Scripts\python.exe"
if (Test-Path $venvPython) {
  $python = $venvPython
} else {
  $python = "python"
}

# Ensure dependencies for tooling & project
& $python -m pip install -q --upgrade pip > $null 2>&1
& $python -m pip install -q black ruff > $null 2>&1
if (Test-Path .\requirements.txt) {
  & $python -m pip install -q -r .\requirements.txt > $null 2>&1
}

# Format and lint-fix
& $python -m black .
& $python -m ruff check --fix .

# Choose detector script
$script = ""
switch ($Edition) {
  "basic"    { $script = ".\fortnite_skin_detector.py" }
  "advanced" { $script = ".\fortnite_detector_advanced.py" }
  "ultimate" { $script = ".\fortnite_detector_ultimate.py" }
}

# Run detector
if ($TestOverlay) {
  Write-Host "Overlay test not implemented in fast version"
} else {
  $args = @()
  if ($ModelPath -ne "") { $args += @("--model", $ModelPath) }
  & $python $script @args
}
