# Instala a Jornada no Windows.
#
# A Jornada roda dentro do Ubuntu (WSL2), como os laboratorios. Este script a
# instala la e cria, no Windows, o comando `jornada` e um atalho. Nao precisa de
# administrador, a nao ser para ligar o WSL pela primeira vez (ele avisa).
#
#   powershell -ExecutionPolicy Bypass -File install.ps1
param(
    [string]$Distro = "",
    [string]$Repo = "https://github.com/sudoers-ai/jornada_app.git",
    [switch]$SemAtalho,
    # so para os testes automaticos: o Ubuntu do CI do GitHub roda como root
    [switch]$PermitirRoot
)
# "Stop" faria o PowerShell 5.1 abortar com qualquer aviso que o wsl.exe escreva em stderr
$ErrorActionPreference = "Continue"
# O "~" vai entre aspas porque o PowerShell 7 troca um ~ solto pela pasta do Windows.
$env:WSL_UTF8 = "1"   # sem isto, o wsl.exe escreve em UTF-16 e os nomes saem truncados

function Parar([string]$texto) {
    Write-Host ""
    Write-Host $texto
    Write-Host ""
    exit 1
}

# ------------------------------------------------------------------ WSL
if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
    Parar "Falta o WSL2. Abra o PowerShell como administrador, rode  wsl --install  , reinicie o computador e rode este script de novo."
}
# Sem o WSL, ou sem nenhuma distribuicao, o wsl.exe responde com um texto de ajuda no lugar
# da lista. Nome de distribuicao nao tem espaco, entao o texto nao passa por distribuicao.
$lista = @(& wsl.exe --list --quiet 2>$null)
if ($LASTEXITCODE -ne 0) { $lista = @() }
$distros = @($lista | ForEach-Object { ($_ -replace "`0", "").Trim() } |
    Where-Object { $_ -match '^[A-Za-z0-9][A-Za-z0-9._-]*$' -and $_ -notlike "docker-desktop*" })
if ($distros.Count -eq 0) {
    Parar "Falta o Ubuntu no WSL. Abra o PowerShell como administrador, rode  wsl --install -d Ubuntu  , reinicie o computador, crie o usuario do Ubuntu e rode este script de novo."
}
if (-not $Distro) {
    $Distro = @($distros | Where-Object { $_ -like "Ubuntu*" })[0]
    if (-not $Distro) { $Distro = $distros[0] }
}
if ($distros -notcontains $Distro) {
    Parar "Nao achei a distribuicao '$Distro' no WSL. Encontrei: $($distros -join ', ')"
}
Write-Host "Usando $Distro (WSL)."

# Ubuntu recem-instalado, sem o usuario criado, entra como root: a Jornada iria para /root
$uid = "$(& wsl.exe -d $Distro --cd "~" --exec id -u 2>$null)".Trim()
if ($uid -eq "0" -and -not $PermitirRoot) {
    Parar "O Ubuntu ainda nao tem o seu usuario: ele entra como root. Abra o Ubuntu uma vez pelo menu Iniciar, crie o usuario e a senha que ele pede e rode este script de novo."
}

# ------------------------------------------------- ferramentas no Ubuntu
$faltam = @()
foreach ($ferramenta in @("git", "python3", "make")) {
    & wsl.exe -d $Distro --cd "~" --exec which $ferramenta *> $null
    if ($LASTEXITCODE -ne 0) { $faltam += $ferramenta }
}
if ($faltam.Count -gt 0) {
    Write-Host "Instalando no Ubuntu: $($faltam -join ', '). Ele pode pedir a senha do seu usuario do Ubuntu."
    & wsl.exe -d $Distro --cd "~" --exec sudo apt-get update
    & wsl.exe -d $Distro --cd "~" --exec sudo apt-get install -y @faltam
    if ($LASTEXITCODE -ne 0) { Parar "Nao consegui instalar $($faltam -join ', ') no Ubuntu. O motivo esta acima." }
}

# --------------------------------------------------------------- Jornada
$destino = ".local/share/jornada"
& wsl.exe -d $Distro --cd "~" --exec test -d "$destino/.git"
if ($LASTEXITCODE -ne 0) {
    & wsl.exe -d $Distro --cd "~" --exec git clone --depth 1 $Repo $destino
    if ($LASTEXITCODE -ne 0) { Parar "Nao consegui baixar a Jornada. O motivo esta acima." }
}
& wsl.exe -d $Distro --cd "~" --exec bash "$destino/install.sh"
if ($LASTEXITCODE -ne 0) { Parar "A instalacao dentro do Ubuntu falhou. O motivo esta acima." }

# ------------------------------------------------- comando no Windows
$pasta = Join-Path $env:LOCALAPPDATA "Jornada"
New-Item -ItemType Directory -Force -Path $pasta | Out-Null
$cmd = Join-Path $pasta "jornada.cmd"
# bash -l carrega o PATH do Ubuntu (e o docker do Docker Desktop)
$linhas = @("@echo off", "wsl.exe -d $Distro --cd ~ --exec bash -l .local/bin/jornada %*")
Set-Content -Path $cmd -Value $linhas -Encoding ASCII

$caminho = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not $caminho) { $caminho = "" }
if (($caminho -split ";") -notcontains $pasta) {
    [Environment]::SetEnvironmentVariable("Path", ($caminho.TrimEnd(";") + ";" + $pasta).TrimStart(";"), "User")
}
if (-not $SemAtalho) {
    $atalho = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "Jornada.lnk"))
    $atalho.TargetPath = $cmd
    $atalho.Description = "Jornada: as disciplinas da Liga Sudoers"
    $atalho.Save()
}

& wsl.exe -d $Distro --cd "~" --exec bash -lc "command -v docker" *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Falta o Docker no Ubuntu: instale o Docker Desktop e ligue Settings > Resources > WSL integration > $Distro."
}
Write-Host ""
Write-Host "Jornada instalada. Feche e abra o PowerShell e digite: jornada"
if (-not $SemAtalho) { Write-Host "Ou use o atalho Jornada na area de trabalho." }
exit 0
