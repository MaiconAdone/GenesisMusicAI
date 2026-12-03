# Gera uma composicao. Ex.: .\start.ps1 -Key F -Scale major -Bpm 110 -Seed 7
param([string]$Key = 'D', [string]$Scale = 'minor', [double]$Bpm = 96, [int]$Seed = 42)
Set-Location $PSScriptRoot
.venv\Scripts\python.exe scripts\compose.py --key $Key --scale $Scale --bpm $Bpm --seed $Seed
