param([switch]$App, [switch]$Desktop, [switch]$Tat)
$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
$py = ".\.venv\Scripts\python.exe"
function Dong($ok, $ten, $ghi) { $k = if ($ok) { "[ OK ]" } else { "[LOI ]" }; Write-Host ("{0} {1,-22} {2}" -f $k, $ten, $ghi) -ForegroundColor $(if ($ok) { "Green" } else { "Red" }) }

if ($Tat) { & $py -m tools.chay_llm --tat; exit }
if ($Desktop) { Start-Process ".\.venv\Scripts\pythonw.exe" -ArgumentList "-X utf8 -m desktop.app" -WorkingDirectory $PSScriptRoot; exit }

$os = Get-CimInstance Win32_OperatingSystem
$ram = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
Write-Host "RAM trống: $ram GB (llama-server cấu hình E dùng nhiều nhất; đóng bớt trình duyệt/ứng dụng nặng nếu < 18 GB)"

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    $dd = "$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe"
    if (-not (Test-Path $dd)) { $dd = "C:\Program Files\Docker\Docker\Docker Desktop.exe" }
    Write-Host "Đang mở Docker Desktop..."
    Start-Process $dd
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep 5; docker info *> $null; if ($LASTEXITCODE -eq 0) { break } }
}
docker start bds_qdrant *> $null
$q = $null
for ($i = 0; $i -lt 20; $i++) { try { $q = Invoke-RestMethod http://127.0.0.1:6333/collections -TimeoutSec 3; break } catch { Start-Sleep 2 } }
Dong ($q -ne $null) "Qdrant :6333" ($(if ($q) { ($q.result.collections.name -join ", ") } else { "không lên – mở Docker Desktop xem container bds_qdrant" }))

$pg = Get-Service postgresql-x64-19 -ErrorAction SilentlyContinue
Dong ($pg -and $pg.Status -eq "Running") "PostgreSQL 19" ($(if ($pg) { $pg.Status } else { "không thấy dịch vụ" }) + $(if ($pg -and $pg.Status -ne "Running") { " – mở PowerShell quyền Admin: Start-Service postgresql-x64-19" } else { "" }))

$tess = Test-Path "C:\Program Files\Tesseract-OCR\tesseract.exe"
Dong $tess "Tesseract OCR" ($(if ($tess) { "có, tiếng Việt từ .cache\tessdata" } else { "không thấy C:\Program Files\Tesseract-OCR\tesseract.exe" }))

& $py -X utf8 -m tools.chay_llm
$h = $null; try { $h = Invoke-RestMethod http://127.0.0.1:8080/health -TimeoutSec 5 } catch {}
Dong ($h -and $h.status -eq "ok") "llama-server :8080" ($(if ($h) { "cấu hình E, " + $h.status } else { "không lên – xem data\llm\llama_server.log" }))

$gpu = (nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader) 2>$null
Write-Host "GPU: $gpu (BGE-M3 + reranker nạp thêm ~2,5 GB khi có câu hỏi đầu tiên)"

if ($App) {
    Write-Host "Mở giao diện: http://localhost:8501  (Ctrl+C để tắt). Chỉ mở MỘT phiên giao diện – mỗi phiên nạp riêng mô hình lên GPU."
    & ".\.venv\Scripts\streamlit.exe" run app/streamlit_app.py
}
