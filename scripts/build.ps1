# Arma el ejecutable (PyInstaller, onedir) en dist\ y corre el test de humo.
# Requiere: pip install -e ".[dev,build]". El ejecutable es para este SO.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$py = ".venv\Scripts\python.exe"
$nombre = "desarrollo_api_dcero"
try {
    # El .pyd del driver se carga por ruta (no por import) y collect-all no lo
    # incluye: se agrega a mano, junto a los demas archivos del paquete.
    # mssql_python_odbc (el proveedor ODBC) se importa recien al conectar:
    # sin collect-all el ejecutable falla con ImportError en la primera consulta.
    $pyd = (& $py -c "import glob, os, importlib.util as u; d = os.path.dirname(u.find_spec('mssql_python').origin); print(glob.glob(os.path.join(d, 'ddbc_bindings*.pyd'))[0])").Trim()
    if (Test-Path "dist\$nombre") { Remove-Item -Recurse -Force "dist\$nombre" }
    & $py -m PyInstaller src\desarrollo_api_dcero\__main__.py `
        --name $nombre --onedir --clean --noconfirm --log-level WARN `
        --paths src `
        --collect-submodules uvicorn `
        --collect-all mssql_python `
        --collect-all mssql_python_odbc `
        --add-binary "${pyd};mssql_python"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    New-Item -ItemType Directory -Force "dist\$nombre\config" | Out-Null
    Copy-Item config\config.toml "dist\$nombre\config\config.example.toml"
    Copy-Item config\.env.example "dist\$nombre\config\.env.example"
    & $py -m pytest -m humo
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $mb = (Get-ChildItem -Recurse "dist\$nombre" | Measure-Object -Sum Length).Sum / 1MB
    Write-Host ("Ejecutable: dist\{0} ({1:N0} MB)" -f $nombre, $mb)
}
finally {
    # build\ es temporal: se borra aun si el build falla.
    Remove-Item -Recurse -Force build, "$nombre.spec" -ErrorAction SilentlyContinue
}
