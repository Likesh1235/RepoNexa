# RepoNexa
**One-click GitHub publishing for Windows, with safe Git error recovery.**

![RepoNexa dark dashboard](docs/dashboard.png)

[View the light-mode dashboard](docs/dashboard-light.png)

RepoNexa lets you choose a folder, enter a GitHub repository, and push the project from a local browser dashboard instead of typing Git commands. A deterministic Git engine performs the work; optional local AI explains errors without running arbitrary commands.

## Quick start (Windows)
1. Extract `RepoNexa-v2.0.zip` to a normal project folder (not inside the project you want to upload).
2. If you already have Python 3.10+ and Git installed, double-click **start.bat**. No Python packages are needed.
3. Otherwise, double-click **setup.bat** to use WinGet, or install [Python](https://www.python.org/downloads/windows/) and [Git for Windows](https://git-scm.com/download/win). [GitHub CLI](https://cli.github.com/) is optional but enables private repository creation and one-click sign-in. Reopen the app after setup.
4. The app launches in your default browser. Keep its launcher window open. In RepoNexa, choose **Browse** and select your project folder (not an entire drive or home directory).
5. Paste the GitHub repository URL, e.g. `https://github.com/yourname/myproject`, or enter `yourname/myproject`.
6. For an empty new repository, create it in GitHub first, or tick **Create missing repository as PRIVATE** (requires signed-in GitHub CLI).
7. Fill in your commit name/email if Git doesn't already know them. You can use your GitHub noreply email if you want your real address hidden in commits.
8. If authentication is needed, use **GitHub sign-in** and follow the GitHub browser sign-in. RepoNexa itself does not save credentials or ask for a PAT.
9. Click **SMART PUSH**. Read the live log; a success result means the remote commit was verified.

A GitHub repository's visibility is controlled on GitHub. When pointing at an existing **public** repo, clicking Smart push publishes the eligible files publicly. Use only your own projects or projects you have permission to publish.

## What it handles

| Situation | RepoNexa behavior |
|---|---|
| Folder not yet a Git repo | Initializes it and selects the remote/default branch |
| Missing .gitignore | Creates a conservative ignore template, if enabled |
| Local changes | Stages and commits eligible files |
| Unconfigured identity | Uses supplied identity only if missing |
| Empty/new remote | Pushes and configures upstream |
| Repeated push/no changes | Verifies current remote commit |
| Remote ahead / fetch first | Fetches, safely integrates compatible changes, retries a non-fast-forward rejection once |
| Separate histories (e.g. README created on GitHub) | Stops unless you explicitly opt in to combining histories |
| Conflicting merge | Aborts the attempted integration; preserves local commit |
| Merge would delete a tracked local file | Aborts integration; preserves tracked file |
| Different origin or push URL | Stops rather than replacing the user's remote |
| Possible key/token or large file | Blocks push and identifies file; checks outgoing commit history too |
| Authentication/branch protection/network | Explains next action without bypassing GitHub |
| Unknown error | Shows plain-English rule guidance; optionally asks a local Ollama model to explain |

**Safety limits:** Secret scanning is heuristic, not a complete security audit. Review project contents and repository visibility before you publish, especially datasets, private documents, data files, and hardcoded credentials. The app never force-pushes, rewrites history, deletes project files intentionally, or executes AI-generated commands. It does create local commits, change staging state, and may create an opted-in merge commit or a missing .gitignore. If a push stops, your changes may remain committed locally. A repository's existing hooks/configuration still apply.

Ordinary GitHub files at or above 100 MiB are blocked rather than silently excluded. Configure Git LFS yourself if you intentionally need large assets. Existing merge/rebase operations and unresolved conflicts are not modified. Not every Git error can be automatically fixed safely.

## Optional AI explanation
Install [Ollama](https://ollama.com/) and download a local model. After an error, click **AI Explain last error** to request an explanation from the first installed non-cloud model. The request goes to loopback port 11434 with a redacted error, not project source. It is advisory only. No cloud model is selected and no AI-suggested commands are executed. The normal upload workflow does not require an LLM, API key, or internet access beyond talking to GitHub.

## Architecture

- `app.py` — token-protected loopback HTTP backend, live operation status, inspection and launch.
- `web/` — responsive dashboard, light/dark themes, workflow progress, logs, session history and help.
- `picker.py` — native folder selection.
- `engine.py` — explicit Git subprocess arguments, repo validation, secret scan, safe merge, push verification.
- `diagnose.py` — offline error guidance and optional Ollama API requests.
- `tests/` — repeatable local Git integration and AI-adapter unit tests.
- `start.bat` — double-click launcher.
- `setup.bat` — optional Windows prerequisite setup.
- `TEST_RESULTS.txt` — verification result from the build environment.

## Testing
Automated tests use temporary local bare Git repositories, not your GitHub account. To run them for development:
```shell
python -m unittest discover -s tests -v
```

The Git engine was tested against actual Git commands for initial and repeat pushes, automatic integration, conflicts, remote deletions, wrong destinations, oversized files, secrets and unrelated histories. AI adapter tests use mocked responses. The HTTP API has authorization checks and tests. The browser integration test runs the dashboard with Chromium, inspects a project, clicks Smart push, verifies a local bare Git repository, checks history, and toggles themes. Windows folder selection, interactive GitHub authentication, and real Ollama inference need validation on a Windows machine. No GitHub credentials or project files from your computer were used in these tests.

This is a working v2 dashboard, not a guarantee that every possible Git/OS/provider error can be fixed.
