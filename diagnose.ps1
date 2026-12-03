# Diagnostico do ambiente Genesis Music AI (somente leitura)
$ErrorActionPreference = 'Continue'
Get-PSDrive D | Format-Table -AutoSize
(Get-CimInstance Win32_Processor).Name
"RAM GB: " + [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)
py -0p
foreach ($c in 'git --version','node --version','npm --version','code --version','ffmpeg -version') {
    try { Invoke-Expression $c 2>$null | Select-Object -First 1 } catch { "$c : nao encontrado" }
}
try { nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv } catch { 'nvidia-smi nao encontrado' }
Test-Path "$PSScriptRoot\.venv\Scripts\python.exe"
