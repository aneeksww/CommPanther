pip install pyinstaller

pyinstaller --noconfirm --onefile --noconsole `
    --name CommPantherService `
    --paths src `
    --collect-all googleapiclient `
    --collect-all google_auth_oauthlib `
    --collect-all pydantic `
    src/commpanther/service/__main__.py

pyinstaller --noconfirm --onefile --noconsole `
    --name CommPanther `
    --paths src `
    --collect-all customtkinter `
    --collect-all googleapiclient `
    --collect-all pydantic `
    src/commpanther/ui/__main__.py

Write-Host "Done. exe files are in dist/"