$studioDir = "$env:LOCALAPPDATA\Leonida\Studio"
Start-Process pythonw.exe -ArgumentList "`"$studioDir\server.py`"" -WindowStyle Hidden
Start-Sleep -Milliseconds 700
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path $edge)) { $edge = "C:\Program Files\Microsoft\Edge\Application\msedge.exe" }
Start-Process $edge -ArgumentList "--app=http://localhost:18492 --window-size=1060,720"
