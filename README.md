# Personal AI Guardian

Guardian is a privacy-first desktop assistant for planning daily tasks and, when you choose, recording local activity. The desktop app uses a dark navy dashboard with blue and cyan highlights. Monitoring stays off until you start a session.

## Requirements

- Python 3.10 or newer
- Windows 11 for the initial platform
- Chrome or Microsoft Edge 120 or newer for the optional browser companion

PySide6-Essentials provides the desktop interface. SQLite and the monitoring services use the Python standard library.

## Set up and run on Windows

From this folder, create and activate a virtual environment, install the project, and launch it:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m guardian
```

If the Python launcher does not have Python 3.12, use an installed Python 3.10+ interpreter instead.

After setup, double-click **Guardian.exe** to open Guardian without a console window. Keep it in the project folder beside `.venv` and `src`. **Start Guardian.vbs** is an alternative launcher. The terminal command above remains available for troubleshooting.

To rebuild the Windows launcher from the project folder, run the following in PowerShell.

```powershell
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /target:winexe /reference:System.Windows.Forms.dll /win32icon:src\guardian\assets\guardian.ico /out:Guardian.exe launcher\GuardianLauncher.cs
```

## Daily planner

Open **Daily Planner** to choose a date, add tasks, set planned durations in hours and minutes, edit or remove tasks, reorder the list, mark tasks complete, and select the current task. Changes are saved locally as you make them. The current task is selected explicitly by you.

## App monitoring

Open **Monitoring** and press **Start Monitoring** to begin sampling the foreground app every five seconds. You can pause, resume, or end the session. The activity timeline stores app names, categories, timestamps, and estimated duration. Select an event and use **Review selected category** to change its category locally. Window titles, process IDs, executable paths, keystrokes, screenshots, and private messages are not stored.

## Optional cloud classification

Select a current task in **Daily Planner**. In **Settings**, choose Groq or Gemini and a model, then enable cloud activity classification. Guardian looks for `GROQ_API_KEY` or `GEMINI_API_KEY` in its process environment. Restart Guardian after changing the environment. Keep keys out of task names and project files.

During active monitoring, the selected provider receives the current task name and the app name or website hostname. Uncertain or unavailable results remain **Needs checking** and can be reviewed locally. The dashboard summarizes recorded time and counts foreground browser time only once. Cloud classification is off by default and existing installations must opt in again after upgrading.

Google advises against sending sensitive or confidential information to Gemini unpaid services, which may use submissions to improve products. Review the [Gemini terms](https://ai.google.dev/gemini-api/terms) and [Groq data controls](https://console.groq.com/docs/your-data) before enabling a provider. Model availability and quotas can change.

## Optional browser companion

The unpacked Chromium extension is in the `browser_extension` folder. In Chrome, open `chrome://extensions`; in Edge, open `edge://extensions`. Turn on developer mode, choose **Load unpacked**, and select the `browser_extension` folder. Open the extension popup and enter the local port and pairing token shown in Guardian under **Settings**. Choose **Connect** and approve the browser's optional tab and local connection permissions if you want website tracking.

The companion runs only while Guardian is open and connected. It checks Guardian's session state before reading the active tab's address, and only sends a hostname such as `docs.example.com` while monitoring is active. URL paths, query strings, page titles, page text, forms, passwords, screenshots, and tab identifiers are not sent or stored. Website samples are saved on this computer and use **Needs checking** until reviewed. Disconnect from the extension popup or regenerate its pairing token in Settings.

## Local data and privacy

The SQLite database is created at `%LOCALAPPDATA%\Guardian\guardian.sqlite3` on Windows. On Linux, the app uses `$XDG_DATA_HOME/Guardian/guardian.sqlite3`, or `~/.local/share/Guardian/guardian.sqlite3` when `XDG_DATA_HOME` is unset.

Daily plans, tasks, app activity, and optional website-host activity are stored locally. The browser bridge binds only to `127.0.0.1`, uses a local pairing token, and does not write request URLs or tokens to logs. Cloud classification is optional. Webcam analysis is a future feature. Use **Clear Activity History** in Monitoring to remove activity sessions and their app and website events; plans and preferences remain.
