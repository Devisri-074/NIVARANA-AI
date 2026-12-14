$ErrorActionPreference = "Stop"

Write-Host "Starting Nivarana AI Backend on http://127.0.0.1:8000 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd 'c:\Projects\tcs\backend'; C:\Users\devis\AppData\Local\Python\bin\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "Starting Nivarana AI Frontend on http://127.0.0.1:5173 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd 'c:\Projects\tcs\frontend'; npm run dev"
