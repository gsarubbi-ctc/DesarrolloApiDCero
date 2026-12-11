# Verificación completa: lint, formato, tipos y tests (sin integración ni humo).
# Se detiene en el primer fallo y devuelve su exit code.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$py = ".venv\Scripts\python.exe"
$pasos = @(
    @("-m", "ruff", "check", "."),
    @("-m", "ruff", "format", "--check", "."),
    @("-m", "mypy"),
    @("-m", "pytest", "-m", "not integration and not humo")
)
foreach ($paso in $pasos) {
    & $py @paso
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
exit 0
