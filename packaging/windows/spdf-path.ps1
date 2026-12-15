<#
.SYNOPSIS
    Instala ou remove o spdf para este usuário: a pasta do programa e a entrada no PATH.

.DESCRIPTION
    Chamado pelo instalar.cmd (-Install) e pelo remover.cmd (-Uninstall), ao lado deste arquivo.
    Sem administrador: só a pasta %LOCALAPPDATA%\Programs\spdf e o PATH do usuário mudam.

    O PATH é lido e gravado pelo Registro (HKCU\Environment, valor Path), sem expandir as
    entradas com %VARIÁVEL% e gravado como REG_EXPAND_SZ. As outras entradas ficam no mesmo
    texto e na mesma ordem. Não usa setx (corta em 1024 caracteres).

    As funções Add-SpdfPathEntry e Remove-SpdfPathEntry só mexem em texto; os testes as chamam
    com o arquivo carregado por dot-source, sem -Install nem -Uninstall.

    Este arquivo precisa ficar em UTF-8 com BOM: sem o BOM, o Windows PowerShell 5.1 o lê como
    ANSI e as mensagens saem com os acentos trocados.
#>
[CmdletBinding()]
param(
    [switch]$Install,
    [switch]$Uninstall
)

# ---------------------------------------------------------------------------------------------
# Funções puras do PATH
# ---------------------------------------------------------------------------------------------

function ConvertTo-SpdfPathKey {
    # Forma de comparação de uma entrada: variáveis expandidas, sem barra final, sem caixa.
    param([string]$Entry)
    $expanded = [Environment]::ExpandEnvironmentVariables($Entry.Trim())
    return $expanded.TrimEnd('\').ToLowerInvariant()
}

function Split-SpdfPath {
    # As entradas do PATH, sem as vazias do fim (as do meio ficam como estão).
    param([string]$Path)
    $entries = [System.Collections.Generic.List[string]]::new()
    if ($Path) {
        foreach ($item in $Path.Split(';')) { $entries.Add($item) }
    }
    while ($entries.Count -gt 0 -and $entries[$entries.Count - 1].Trim() -eq '') {
        $entries.RemoveAt($entries.Count - 1)
    }
    return , $entries
}

function Add-SpdfPathEntry {
    # Acrescenta Entry no fim. Tira antes a mesma entrada escrita de outro jeito e as entradas de
    # um spdf antigo (outra pasta ...\Programs\spdf), para não ficar duplicado.
    param([string]$Path, [string]$Entry)
    $ours = ConvertTo-SpdfPathKey $Entry
    $kept = [System.Collections.Generic.List[string]]::new()
    foreach ($item in (Split-SpdfPath $Path)) {
        $key = ConvertTo-SpdfPathKey $item
        if ($key -eq $ours -or $key.EndsWith('\programs\spdf')) { continue }
        $kept.Add($item)
    }
    $kept.Add($Entry)
    return ($kept -join ';')
}

function Remove-SpdfPathEntry {
    # Tira só a entrada Entry (escrita de qualquer jeito). Sem ela no PATH, devolve o texto igual.
    param([string]$Path, [string]$Entry)
    $ours = ConvertTo-SpdfPathKey $Entry
    $entries = Split-SpdfPath $Path
    $kept = [System.Collections.Generic.List[string]]::new()
    foreach ($item in $entries) {
        if ((ConvertTo-SpdfPathKey $item) -ne $ours) { $kept.Add($item) }
    }
    if ($kept.Count -eq $entries.Count) { return [string]$Path }
    return ($kept -join ';')
}

# ---------------------------------------------------------------------------------------------
# Instalar e remover
# ---------------------------------------------------------------------------------------------

$script:InUseMessage = '✖ O spdf está aberto. Feche a janela do SearchPDF e os terminais que ' +
    'estão usando o spdf e rode de novo.'
$script:DataReminder = 'A configuração (%APPDATA%\spdf) e o texto guardado do OCR ' +
    '(%LOCALAPPDATA%\spdf) ficaram no seu perfil. Para apagar o texto guardado (dados ' +
    'pessoais), rode "spdf ocr clear" antes de remover, ou apague essas pastas.'

function Get-SpdfTarget {
    # Nunca um caminho relativo: sem LOCALAPPDATA, a cópia e a remoção cairiam na pasta atual.
    $local = $env:LOCALAPPDATA
    if (-not $local -or -not [System.IO.Path]::IsPathRooted($local)) {
        throw 'a variável LOCALAPPDATA não aponta para uma pasta do seu perfil.'
    }
    return (Join-Path $local 'Programs\spdf')
}

function Test-SpdfInUse {
    # Algum spdf.exe ou spdf-gui.exe rodando de dentro da pasta (ou os workers deles).
    param([string]$Folder)
    $prefix = $Folder.TrimEnd('\') + '\'
    foreach ($process in @(Get-Process -Name spdf, spdf-gui -ErrorAction SilentlyContinue)) {
        $exe = $null
        try { $exe = $process.Path } catch { }
        if ($exe -and $exe.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
            return $true
        }
    }
    return $false
}

function Get-SpdfVersion {
    # A versão que um spdf.exe informa (ex.: 0.9.0), ou $null.
    param([string]$Exe)
    if (-not (Test-Path -LiteralPath $Exe)) { return $null }
    try {
        $text = (& $Exe --version 2>$null | Out-String)
        if ($text -match 'spdf\s+(\S+)') { return $Matches[1] }
    } catch { }
    return $null
}

function Remove-SpdfFolder {
    param([string]$Folder)
    if (Test-Path -LiteralPath $Folder) {
        Remove-Item -LiteralPath $Folder -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Get-UserPath {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment')
    try {
        return [string]$key.GetValue('Path', '',
            [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
    } finally { $key.Close() }
}

function Set-UserPath {
    param([string]$Value)
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    try {
        $key.SetValue('Path', $Value, [Microsoft.Win32.RegistryValueKind]::ExpandString)
    } finally { $key.Close() }
    Send-EnvironmentChange
}

function Send-EnvironmentChange {
    # Avisa as janelas abertas (WM_SETTINGCHANGE, "Environment"): os terminais novos já veem o
    # PATH novo, sem sair da sessão.
    if (-not ('Spdf.NativeMethods' -as [type])) {
        Add-Type -Namespace Spdf -Name NativeMethods -MemberDefinition @'
[DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
public static extern System.IntPtr SendMessageTimeout(System.IntPtr hWnd, uint Msg,
    System.UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out System.UIntPtr result);
'@
    }
    $result = [UIntPtr]::Zero
    [void][Spdf.NativeMethods]::SendMessageTimeout([IntPtr]0xffff, 0x1A, [UIntPtr]::Zero,
        'Environment', 2, 5000, [ref]$result)
}

function Invoke-SpdfInstall {
    $source = Join-Path $PSScriptRoot 'programa'
    $target = Get-SpdfTarget
    $new = "$target.new"
    $old = "$target.old"

    if (-not (Test-Path -LiteralPath (Join-Path $source 'spdf.exe'))) {
        Write-Host ('✖ Não foi possível instalar: a pasta "programa" não está ao lado do ' +
            'instalar.cmd. Descompacte o .zip inteiro e rode de novo.')
        return 1
    }
    if (Test-SpdfInUse $target) {
        Write-Host $script:InUseMessage
        return 1
    }

    $version = Get-SpdfVersion (Join-Path $source 'spdf.exe')
    $previous = Get-SpdfVersion (Join-Path $target 'spdf.exe')

    Remove-SpdfFolder $new
    Remove-SpdfFolder $old
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    try {
        Copy-Item -LiteralPath $source -Destination $new -Recurse -Force -ErrorAction Stop
    } catch {
        Remove-SpdfFolder $new
        Write-Host "✖ Não foi possível instalar: $($_.Exception.Message)"
        return 1
    }

    # Troca por renomeação: se um arquivo da pasta antiga estiver em uso, nada muda.
    if (Test-Path -LiteralPath $target) {
        try {
            Rename-Item -LiteralPath $target -NewName (Split-Path $old -Leaf) -ErrorAction Stop
        } catch {
            Remove-SpdfFolder $new
            Write-Host $script:InUseMessage
            return 1
        }
    }
    try {
        Rename-Item -LiteralPath $new -NewName (Split-Path $target -Leaf) -ErrorAction Stop
    } catch {
        if (Test-Path -LiteralPath $old) {
            Rename-Item -LiteralPath $old -NewName (Split-Path $target -Leaf) -ErrorAction SilentlyContinue
        }
        Remove-SpdfFolder $new
        Write-Host "✖ Não foi possível instalar: $($_.Exception.Message)"
        return 1
    }
    Remove-SpdfFolder $old

    $path = Get-UserPath
    $updated = Add-SpdfPathEntry -Path $path -Entry $target
    if ($updated -cne $path) { Set-UserPath $updated }

    $name = if ($version) { "spdf $version" } else { 'spdf' }
    $replaced = ''
    if ($previous -and $version -and $previous -ne $version) { $replaced = " (substituiu a $previous)" }
    Write-Host "✔ $name instalado em $target$replaced. Abra um terminal novo e digite: spdf --version (ou spdf gui, para abrir a janela)"
    return 0
}

function Invoke-SpdfUninstall {
    $target = Get-SpdfTarget
    $old = "$target.old"
    $path = Get-UserPath
    $updated = Remove-SpdfPathEntry -Path $path -Entry $target
    $installed = Test-Path -LiteralPath $target

    if (-not $installed -and $updated -ceq $path) {
        Remove-SpdfFolder "$target.new"
        Remove-SpdfFolder $old
        Write-Host 'Nada a remover.'
        return 0
    }
    if ($installed) {
        if (Test-SpdfInUse $target) {
            Write-Host $script:InUseMessage
            return 1
        }
        Remove-SpdfFolder $old
        try {
            Rename-Item -LiteralPath $target -NewName (Split-Path $old -Leaf) -ErrorAction Stop
        } catch {
            Write-Host $script:InUseMessage
            return 1
        }
        Remove-Item -LiteralPath $old -Recurse -Force -ErrorAction SilentlyContinue
    }
    Remove-SpdfFolder "$target.new"
    if ($updated -cne $path) { Set-UserPath $updated }

    Write-Host '✔ spdf removido.'
    Write-Host $script:DataReminder
    return 0
}

if ($Install -or $Uninstall) {
    try {
        if ($Install) { $code = Invoke-SpdfInstall } else { $code = Invoke-SpdfUninstall }
    } catch {
        $verb = if ($Install) { 'instalar' } else { 'remover' }
        Write-Host "✖ Não foi possível ${verb}: $($_.Exception.Message)"
        $code = 1
    }
    exit $code
}
