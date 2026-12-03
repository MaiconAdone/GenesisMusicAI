# Cria o ambiente local (tudo em D:\GenesisMusicAI)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:PIP_CACHE_DIR = "$PSScriptRoot\.cache\pip"
$env:HF_HOME = "$PSScriptRoot\.cache\huggingface"
$env:TORCH_HOME = "$PSScriptRoot\.cache\torch"
if (-not (Test-Path .venv)) { py -3.12 -m venv .venv }
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m pytest -q
