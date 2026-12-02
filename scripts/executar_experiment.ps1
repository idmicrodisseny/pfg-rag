# Llança l'execució d'un experiment al portàtil del TFG amb totes les comprovacions prèvies.
#
# Ús (des de C:\dev\pfg-rag):
#   .\scripts\executar_experiment.ps1 -Experiment 2 -Assaig     # prova amb F1 i K1, una repetició
#   .\scripts\executar_experiment.ps1 -Experiment 2             # execució completa
#
# Si PowerShell no deixa executar scripts, una sola vegada:
#   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

param(
    [Parameter(Mandatory = $true)][int]$Experiment,
    [switch]$Assaig
)

$ErrorActionPreference = "Stop"
$arrel = Split-Path -Parent $PSScriptRoot
Set-Location $arrel

# Sortida en UTF-8, perquè els accents es vegin bé al fitxer de resultats
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"

# 1. Entorn virtual del projecte
& "$arrel\venv\Scripts\Activate.ps1"
Write-Host "Python: $(python --version)"

# 2. Ollama en marxa (si no respon, s'engega en segon pla)
function Ollama-Respon { try { ollama ps *> $null; return $LASTEXITCODE -eq 0 } catch { return $false } }
if (-not (Ollama-Respon)) {
    Write-Host "Ollama no respon: s'engega..."
    Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden
    for ($i = 0; $i -lt 30 -and -not (Ollama-Respon); $i++) { Start-Sleep -Seconds 1 }
    if (-not (Ollama-Respon)) { throw "No s'ha pogut engegar Ollama. Obre l'aplicació d'Ollama i torna-ho a provar." }
}
Write-Host "Ollama: en marxa"

# 3. Avisos sobre les condicions de l'execució (els temps depenen del maquinari)
$bateria = Get-CimInstance -ClassName Win32_Battery -ErrorAction SilentlyContinue
if ($bateria -and $bateria.BatteryStatus -eq 1) {
    Write-Warning "El portàtil funciona amb bateria. Endolla'l abans d'una execució completa."
}

# 4. Execució
$data = Get-Date -Format "yyyyMMdd_HHmm"
Set-Location "$arrel\web"
if ($Assaig) {
    $sortida = "$arrel\results\exec_${Experiment}_assaig_$data.txt"
    python -u manage.py executar_experiment $Experiment --preguntes F1 K1 --repeticions 1 *> $sortida
} else {
    $sortida = "$arrel\results\exec_${Experiment}_$data.txt"
    python -u manage.py executar_experiment $Experiment *> $sortida
}
Write-Host "Fet. Sortida a $sortida"
Get-Content $sortida -Tail 5
