# Levanta el servidor del compatibilizador y un tunel de Cloudflare hacia el.
# Al cerrar la ventana, el sitio deja de estar en linea.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$puerto = 8770
$local = "http://127.0.0.1:$puerto"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Falta uv: https://docs.astral.sh/uv/' }
# Si cloudflared no esta en el PATH, su ruta va en .env como CLOUDFLARED=...
$de_env = if (Test-Path .env) { [regex]::Match([IO.File]::ReadAllText("$PSScriptRoot\.env"), '(?m)^CLOUDFLARED=([^\r\n]+)').Groups[1].Value.Trim() }
$cloudflared = @(
    (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
    $de_env
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue) {
    throw "El puerto $puerto ya esta en uso: el sitio parece estar levantado en otra ventana."
}

# Clave para subir proyectos: se crea una vez y queda solo en .env, que no va a git.
$env_local = if (Test-Path .env) { [IO.File]::ReadAllText("$PSScriptRoot\.env") } else { '' }
if ($env_local -notmatch '(?m)^LICITACIONES_CLAVE=\S+') {
    $bytes = New-Object byte[] 12
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $clave = ([BitConverter]::ToString($bytes) -replace '-', '').ToLower()
    [IO.File]::AppendAllText("$PSScriptRoot\.env", "`nLICITACIONES_CLAVE=$clave`n")
}
if (-not $env:DEEPSEEK_API_KEY) {
    $env:DEEPSEEK_API_KEY = [Environment]::GetEnvironmentVariable('DEEPSEEK_API_KEY', 'User')
}
if (-not $env:DEEPSEEK_API_KEY -and $env_local -notmatch '(?m)^DEEPSEEK_API_KEY=\S+') {
    Write-Host 'Sin DEEPSEEK_API_KEY: los planos se cruzan solo por reglas.' -ForegroundColor Yellow
}

function Start-Servidor {
    Start-Process "$PSScriptRoot\.venv\Scripts\python.exe" -NoNewWindow -PassThru `
        -ArgumentList '-X', 'utf8', '-m', 'compatibilizador.servidor', '--puerto', $puerto
}

uv sync --quiet
$servidor = $tunel = $null
try {
    $servidor = Start-Servidor
    $estado = $null
    foreach ($i in 1..30) {
        Start-Sleep 1
        try { $estado = Invoke-RestMethod "$local/api/trabajos" -TimeoutSec 3; break } catch { }
    }
    if (-not $estado) { throw 'El servidor no respondio.' }
    if (-not $estado.protegido) { throw 'El servidor no protege la subida: no se abre el tunel.' }

    $enlace = $null
    if ($cloudflared) {
        $registro = Join-Path $env:TEMP "compatibilizador_tunel_$PID.log"
        $tunel = Start-Process $cloudflared -NoNewWindow -PassThru -ArgumentList 'tunnel', `
            '--no-autoupdate', '--loglevel', 'info', '--url', $local, '--logfile', "`"$registro`"" `
            -RedirectStandardError "$registro.err"
        foreach ($i in 1..40) {
            Start-Sleep 1
            $hallado = Select-String -Path $registro -Pattern 'https://[a-z0-9]+-[a-z0-9-]+\.trycloudflare\.com' -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($hallado) { $enlace = $hallado.Matches[0].Value; break }
        }
    }
    if (-not $enlace) { $enlace = 'sin tunel: solo en este computador' }
    # Acceso directo personal: lleva la clave tras el #, que el navegador no envia al servidor.
    if ($enlace -like 'https://*') {
        $clave = [regex]::Match([IO.File]::ReadAllText("$PSScriptRoot\.env"), '(?m)^LICITACIONES_CLAVE=(\S+)').Groups[1].Value
        Set-Content MI_ENLACE.url "[InternetShortcut]`r`nURL=$enlace/#clave=$([Uri]::EscapeDataString($clave))" -Encoding ASCII
    }
    else { Remove-Item MI_ENLACE.url -ErrorAction SilentlyContinue }
    Set-Content ENLACE.txt "Publico: $enlace`r`nLocal:   $local" -Encoding UTF8
    Write-Host "`nCOMPATIBILIZADOR EN LINEA" -ForegroundColor Green
    Write-Host "  Publico: $enlace"
    Write-Host "  Local:   $local"
    Write-Host '  Nadie escribe claves: en este computador no hace falta y tu enlace personal ya la lleva.'
    if ($enlace -like 'https://*') {
        Write-Host '  Se abre tu enlace personal (MI_ENLACE.url), con permiso para subir. No lo compartas.'
        foreach ($i in 1..10) {
            Start-Sleep 2
            try { $null = Invoke-WebRequest $enlace -UseBasicParsing -TimeoutSec 5; break } catch { }
        }
        Start-Process "$PSScriptRoot\MI_ENLACE.url"
    }
    Write-Host '  Deja esta ventana abierta. Para apagar, cierrala.'
    $fallas = 0
    while ($fallas -lt 5) {
        # Si el servidor se cae, se levanta de nuevo sin perder el enlace publico.
        $inicio = Get-Date
        while (-not $servidor.HasExited) { Start-Sleep 2 }
        if (((Get-Date) - $inicio).TotalSeconds -gt 60) { $fallas = 0 }
        $fallas++
        Write-Host 'El servidor se detuvo. Levantandolo de nuevo...' -ForegroundColor Yellow
        $servidor = Start-Servidor
    }
    Write-Host 'El servidor se cae apenas inicia. Revisa el mensaje de arriba.' -ForegroundColor Red
}
finally {
    foreach ($proceso in $tunel, $servidor) {
        if ($proceso -and -not $proceso.HasExited) { taskkill /PID $proceso.Id /T /F | Out-Null }
    }
}
