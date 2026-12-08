# Instala o site "Consulta de Fichas" NESTE computador (rodar no servidor onde ficam as fichas).
# Uso: copie a pasta consulta-fichas para C:\consulta-fichas, crie o config.json
# (a partir do config.exemplo.json) e, no PowerShell COMO ADMINISTRADOR:
#   powershell -ExecutionPolicy Bypass -File C:\consulta-fichas\instalar.ps1

$ErrorActionPreference = "Stop"
$pasta = $PSScriptRoot
if (-not (Test-Path (Join-Path $pasta "config.json"))) {
    Write-Host "Falta o config.json: copie config.exemplo.json para config.json e ajuste-o." -ForegroundColor Red; exit 1
}
$cfg = Get-Content (Join-Path $pasta "config.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$porta = if ($cfg.porta) { [int]$cfg.porta } else { 8080 }
# Firewall: as mesmas redes do config.json (o acesso local 127.0.0.1 não passa pelo firewall)
$redes = @($cfg.redes_permitidas | Where-Object { $_ -notlike "127.*" })

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Write-Host "Execute o PowerShell como Administrador." -ForegroundColor Red; exit 1 }

# 1. Python (o caminho absoluto evita depender do PATH do usuário SYSTEM)
$py = $null
try { $py = (& py -3 -c "import sys; print(sys.executable)" 2>$null) } catch {}
if (-not $py) { try { $py = (Get-Command python -ErrorAction Stop).Source } catch {} }
if (-not $py -or $py -like "*WindowsApps*") {
    Write-Host "Python não encontrado. Instale em https://www.python.org/downloads/ marcando 'Add python.exe to PATH' e 'Install for all users', e rode este script de novo." -ForegroundColor Red
    exit 1
}
if ($py -like "*\Users\*") {
    Write-Host "AVISO: o Python está instalado só para um usuário ($py). Se o site não subir após reiniciar, reinstale o Python 'para todos os usuários'." -ForegroundColor Yellow
}
Write-Host "Python: $py"

# 2. Pasta das fichas
if (-not (Test-Path $cfg.pasta_fichas)) { Write-Host "Pasta de fichas não encontrada: $($cfg.pasta_fichas)" -ForegroundColor Red; exit 1 }
Write-Host "Pasta das fichas: $($cfg.pasta_fichas)"

# 3. Firewall do Windows: só as redes internas, só a porta do site
Get-NetFirewallRule -DisplayName "Consulta Fichas" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName "Consulta Fichas" -Direction Inbound -Protocol TCP -LocalPort $porta `
    -RemoteAddress $redes -Action Allow -Profile Any | Out-Null
Write-Host "Firewall: porta $porta liberada para $($redes -join ', ')"

# 4. Para a versão que estiver rodando (senão a antiga continua servindo a página velha)
Stop-ScheduledTask -TaskName "Consulta Fichas" -ErrorAction SilentlyContinue
$antigos = Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
    Where-Object { $_.CommandLine -match 'app\.py' }
foreach ($p in $antigos) {
    Write-Host "Encerrando versão anterior (PID $($p.ProcessId)): $($p.CommandLine)"
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep 2
$ocupada = Get-NetTCPConnection -LocalPort $porta -State Listen -ErrorAction SilentlyContinue
if ($ocupada) {
    $donos = ($ocupada.OwningProcess | Sort-Object -Unique | ForEach-Object { (Get-Process -Id $_ -ErrorAction SilentlyContinue).Path }) -join ", "
    Write-Host "A porta $porta continua ocupada por: $donos. Encerre esse programa e rode de novo." -ForegroundColor Red
    exit 1
}

# 5. Tarefa agendada: inicia com o Windows, reinicia se cair
$acao = New-ScheduledTaskAction -Execute $py -Argument "app.py" -WorkingDirectory $pasta
$gat = New-ScheduledTaskTrigger -AtStartup
$conf = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Unregister-ScheduledTask -TaskName "Consulta Fichas" -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName "Consulta Fichas" -Action $acao -Trigger $gat -Settings $conf `
    -User "SYSTEM" -RunLevel Highest | Out-Null
Start-ScheduledTask -TaskName "Consulta Fichas"
Write-Host "Tarefa 'Consulta Fichas' criada e iniciada."

# 6. Teste
Start-Sleep 8
try {
    $s = Invoke-RestMethod "http://127.0.0.1:$porta/api/status"
    $ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } | Select-Object -First 1).IPAddress
    Write-Host "`nSITE NO AR: http://$($ip):$porta  (versão $($s.versao), $($s.total) fichas indexadas)" -ForegroundColor Green
} catch {
    Write-Host "`nO site não respondeu. Veja $pasta\logs\sistema.log" -ForegroundColor Red
}
