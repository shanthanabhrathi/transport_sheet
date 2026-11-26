Set-Location $PSScriptRoot
try {
    python -m streamlit run "app_local.py"
} catch {
    & "C:\Users\empir\AppData\Local\Programs\Python\Python314\python.exe" -m streamlit run "$PSScriptRoot\app_local.py"
}
