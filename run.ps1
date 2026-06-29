#Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process; .\run.ps1



# הגדרת עצירה במקרה של שגיאה
$ErrorActionPreference = "Stop"

# 1. יצירת סביבה וירטואלית אם אינה קיימת
if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
}

# 2. הפעלת הסביבה הווירטואלית
Write-Host "Activating virtual environment..." -ForegroundColor Cyan
& .venv\Scripts\Activate.ps1

# 3. שדרוג pip והתקנת הדרישות
Write-Host "Installing dependencies..." -ForegroundColor Cyan
python -m pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

# 4. טעינת משתני סביבה מקובץ .env (אם קיים)
if (Test-Path ".env") {
    Write-Host "Loading .env environment variables..." -ForegroundColor Cyan
    Get-Content .env | ForEach-Object {
        if ($_ -match '^([^=]+)=(.*)$') {
            [System.Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], "Process")
        }
    }
}

# 5. הרצת השרת
Write-Host "→ http://localhost:8000" -ForegroundColor Green
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
