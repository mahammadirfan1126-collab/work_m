# Windows Troubleshooting Assistant

A beginner-friendly Windows desktop utility for diagnosing common system, network, battery, memory, and disk issues.

## Requirements

- Windows 10/11
- Python 3.11+

## Setup

```powershell
cd WindowsTroubleshootingAssistant
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Some repair actions, such as CHKDSK repair, may require Administrator permissions.

## Project Structure

```text
WindowsTroubleshootingAssistant/
  app.py
  requirements.txt
  README.md
  wta/
    __init__.py
    gui.py
    models.py
    system_info.py
    troubleshooters.py
    disk_tools.py
    reports.py
    utils.py
```
