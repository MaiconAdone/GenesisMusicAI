# Cria o ambiente local (tudo em D:\GenesisMusicAI)
# -Gpu instala PyTorch CUDA 12.8 (~2,5 GB de download, ~4,1 GB instalado)
param([switch]$Gpu)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:PIP_CACHE_DIR = "$PSScriptRoot\.cache\pip"
$env:HF_HOME = "$PSScriptRoot\.cache\huggingface"
$env:TORCH_HOME = "$PSScriptRoot\.cache\torch"
if (-not (Test-Path .venv)) { py -3.12 -m venv .venv }
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -e .
if ($Gpu) {
    .venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cu128
    .venv\Scripts\python.exe scripts\gpu_check.py
}
.venv\Scripts\python.exe -m pytest -q
