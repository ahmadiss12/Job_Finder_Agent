# Job Finder Agent

This agent searches for job pages, scrapes job data, ranks new matches, remembers jobs it has already seen, and creates an email report.

## Run

Copy the example preferences first:

```bat
copy preferences.example.json preferences.json
```

Edit `preferences.json` with your job preferences and email address.

```powershell
python main.py
```

## Run With Logging

Copy the example Windows runner first:

```bat
copy run_agent.example.bat run_agent.bat
```

If your project is in a different folder, edit `PROJECT_DIR` inside `run_agent.bat`.

Then use the Windows runner script:

```bat
run_agent.bat
```

It writes logs to:

```text
logs\agent-YYYY-MM-DD_HH-mm-ss.log
```

Local files such as `preferences.json`, `run_agent.bat`, `jobs_memory.json`, `email_preview.txt`, and log files are ignored by Git.

## Optional SerpAPI Search

SerpAPI is the first search provider the agent tries when `SERPAPI_API_KEY` is set.

PowerShell:

```powershell
$env:SERPAPI_API_KEY="your-serpapi-api-key"
python main.py
```

Command Prompt:

```bat
set SERPAPI_API_KEY=your-serpapi-api-key
python main.py
```

Permanent user environment variable for Task Scheduler:

```powershell
[Environment]::SetEnvironmentVariable("SERPAPI_API_KEY", "your-serpapi-api-key", "User")
```

After setting a permanent variable, sign out/in or restart Windows before expecting scheduled tasks to see it.

## Optional Tavily Search

DuckDuckGo HTML search may block automated requests. For reliable search, create a Tavily API key and set it before running the agent:

```powershell
$env:TAVILY_API_KEY="tvly-your-api-key"
python main.py
```

Search provider order:

1. SerpAPI if `SERPAPI_API_KEY` is set
2. Tavily if `TAVILY_API_KEY` is set
3. DuckDuckGo HTML search
4. `seed_urls` from `preferences.json`

## Optional Gmail Sending

The agent always writes an email preview to `email_preview.txt`. To send real email through Gmail, set:

```powershell
$env:SMTP_HOST="smtp.gmail.com"
$env:SMTP_PORT="587"
$env:SMTP_USERNAME="your-email@gmail.com"
$env:SMTP_PASSWORD="your-google-app-password"
$env:SMTP_FROM="your-email@gmail.com"
python main.py
```

Use a Google App Password, not your normal Gmail password.

Permanent user environment variables for Task Scheduler:

```powershell
[Environment]::SetEnvironmentVariable("SMTP_HOST", "smtp.gmail.com", "User")
[Environment]::SetEnvironmentVariable("SMTP_PORT", "587", "User")
[Environment]::SetEnvironmentVariable("SMTP_USERNAME", "your-email@gmail.com", "User")
[Environment]::SetEnvironmentVariable("SMTP_PASSWORD", "your-google-app-password", "User")
[Environment]::SetEnvironmentVariable("SMTP_FROM", "your-email@gmail.com", "User")
```

## Schedule On Windows

1. Open Windows Start.
2. Search for `Task Scheduler`.
3. Click `Create Basic Task`.
4. Name it `Job Finder Agent`.
5. Choose `Daily`.
6. Pick the time you want it to run.
7. Choose `Start a program`.
8. Program/script:

```text
E:\ua\aiagent\run_agent.bat
```

9. Start in:

```text
E:\ua\aiagent
```

10. Finish.

Useful task settings:

- Enable `Run task as soon as possible after a scheduled start is missed`.
- Enable `Wake the computer to run this task` if you want Windows to try waking from sleep.
- Your PC must still be powered on and connected to the internet.
