$ErrorActionPreference = 'Stop'
try {
    $root = Split-Path -Parent $MyInvocation.MyCommand.Path
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    if ([string]::IsNullOrWhiteSpace($desktop)) { throw 'Windows desktop folder was not found' }
    $link = Join-Path $desktop '聲巡 EchoPatrol AI 語音偵測.lnk'
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($link)
    $shortcut.TargetPath = Join-Path $root 'start_website.bat'
    $shortcut.WorkingDirectory = $root
    $shortcut.Description = '聲巡 EchoPatrol AI voice detection website'
    $icon = Join-Path $root 'voice_app.ico'
    if (Test-Path $icon) { $shortcut.IconLocation = $icon + ',0' }
    $shortcut.Save()
    Write-Host 'Desktop shortcut created:' $link
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
