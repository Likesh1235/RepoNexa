<p align="center">
  <img src="readme-assets/hero.png" alt="RepoNexa — Ship with confidence. Dark and light dashboard screenshots in a dimensional layout." width="100%">
</p>

<p align="center">
  <strong>A local-first Git publishing studio that takes your project from folder to verified GitHub commit.</strong>
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-7762F3?style=flat-square&amp;logo=python&amp;logoColor=white">
  <img alt="Windows first" src="https://img.shields.io/badge/Platform-Windows-0078D4?style=flat-square">
  <img alt="Local first" src="https://img.shields.io/badge/Architecture-Local--first-2BAF86?style=flat-square">
  <a href="TEST_RESULTS.txt"><img alt="26 tests passed" src="https://img.shields.io/badge/Tests-26%2F26%20passed-2BAF86?style=flat-square"></a>
  <a href="https://github.com/Likesh1235/RepoNexa/commit/9c2e54e46e2ca48d2ff2eb1f10d39b65b990e98d"><img alt="Live GitHub push verified" src="https://img.shields.io/badge/Live%20push-Verified-2BAF86?style=flat-square&amp;logo=github"></a>
</p>

<p align="center">
  <a href="https://likesh1235.github.io/RepoNexa/">Website &amp; interactive demo</a> ·
  <a href="#overview">Overview</a> ·
  <a href="#dashboard">Dashboard</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#testing">Testing</a>
</p>

---

## Overview

Publishing a project to GitHub should not require remembering a sequence of commands or troubleshooting rejected pushes for hours. **RepoNexa** is a Windows-first developer tool designed to simplify that workflow without sacrificing control over Git.

Select a local folder, enter a GitHub repository, and click **Smart Push**. RepoNexa validates the destination, checks eligible files and outgoing history, handles safe Git operations, and verifies the remote commit after publication.

Its deterministic Git engine handles the actual work. An optional local AI model explains unfamiliar errors without executing generated commands.

> **Design principle:** Automate the routine. Explain the uncertain. Stop before destructive changes.

## Dashboard

**[Visit the product website and interactive demo](https://likesh1235.github.io/RepoNexa/)**. The hosted page is a public walkthrough and download hub; actual Git operations run only in the locally installed app.

A responsive, browser-based interface runs locally on your computer. No hosted dashboard account or cloud AI subscription is required.

![RepoNexa dark-mode dashboard](docs/dashboard.png)

<details>
  <summary><strong>Explore light mode</strong></summary>
  <br>
  <img src="docs/dashboard-light.png" alt="RepoNexa light-mode dashboard" width="100%">
</details>

### Key capabilities

| Capability | What RepoNexa does |
| :--- | :--- |
| **One-click publishing** | Initialize a repo, stage eligible changes, commit, synchronize, push, and verify. |
| **Project inspection** | Preview the source folder, repository status, target branch, and changed files before publishing. |
| **Safe Git recovery** | Fetch remote history, integrate compatible changes, and retry a non-fast-forward rejection once. |
| **Destination validation** | Stop when an existing origin or push URL differs from the requested target. |
| **Credential and size checks** | Detect common secret patterns, private-key filenames, and oversized files, including outgoing history. |
| **Protection against destructive merges** | Abort conflicting integrations or remote changes that would remove tracked local files. |
| **Repository creation** | Optionally create a missing private repository through authenticated GitHub CLI. |
| **Live execution monitor** | Follow five pipeline stages, inspect the live log, and review session history. |
| **Local AI guidance** | Explain errors using rule-based guidance or an optional installed Ollama model. |

## How the push pipeline works

```mermaid
flowchart LR
    A["01 · Validate"] --> B["02 · Scan"]
    B --> C["03 · Commit & sync"]
    C --> D["04 · Publish"]
    D --> E["05 · Verify"]
    B -. "Risk detected" .-> F["Safe stop"]
    C -. "Conflict or deletion" .-> F
    D -. "Access or protection error" .-> F
    E --> G["Remote SHA matches local HEAD"]
```

1. **Validate:** Confirm the project folder, repository URL, and branch.
2. **Scan:** Inspect unignored files and detect potential secrets or large data files.
3. **Commit and sync:** Create a local commit when needed; fetch and integrate compatible remote updates.
4. **Publish:** Push to the selected GitHub destination without force-pushing.
5. **Verify:** Compare the remote reference with the local commit and report the result.

## Quick start

### Requirements

| Required | Optional |
| :--- | :--- |
| Windows 10/11 | GitHub CLI for guided sign-in and private repository creation |
| Python 3.10+ | Ollama and an already downloaded local model for AI explanations |
| Git for Windows | A GitHub account with write access to the target repository |

**No third-party Python packages are required for the standard app.**

### 1. Download and launch

Download the source using [Code → Download ZIP](https://github.com/Likesh1235/RepoNexa/archive/refs/heads/main.zip), extract it, then:

- Double-click **`start.bat`** if Python and Git are installed.
- If a prerequisite is missing, run **`setup.bat`** or install [Python](https://www.python.org/downloads/windows/) and [Git for Windows](https://git-scm.com/download/win).

RepoNexa opens in your default browser. Keep the launcher window open while the app is running.

### 2. Connect a repository

1. Click **Browse** to select the root folder of your local project.
2. Enter your repository URL, such as `https://github.com/yourname/myproject`, or `yourname/myproject`.
3. Enter a commit message and, if needed, a target branch. Leave the branch empty for automatic selection.
4. Click **Set identity**, then **Use my GitHub identity** to autofill your signed-in GitHub CLI account’s ID-based noreply email, or enter your commit name and GitHub-linked email manually. Verify the address in GitHub Settings → Emails. Both fields override Git identity for this push only; leave both blank to use the existing configuration. Use your GitHub noreply address to avoid exposing your personal email. Inspect the effective author before publishing.
5. If authentication is required, click **GitHub sign-in** and authorize GitHub CLI in your browser, or use your existing Git Credential Manager sign-in.

### 3. Publish

Click **Inspect project** to preview the local status, then **Smart Push**. Wait for the green **Remote verified** status. You can open the published repository directly from the dashboard.

> [!IMPORTANT]
> An existing public GitHub repository makes eligible files publicly accessible. Verify the destination and contents before publishing. Only upload material you own or have permission to share.

## Recovery behavior

| Scenario | Automatic handling |
| :--- | :--- |
| Git has not been initialized | Initialize the repository and select a branch. |
| Missing ignore file | Create a conservative `.gitignore` only when enabled and no file exists. |
| Remote has advanced | Fetch and safely merge compatible changes. |
| Separate Git histories | Stop unless explicitly opted in to combine unrelated histories. |
| Merge conflict or tracked file removal | Abort the attempted integration to preserve local work. |
| Wrong origin or push URL | Stop without silently replacing the configured destination. |
| Possible secret or oversized file | Block the push and identify the suspect file. |
| Authentication, network, or protected branch | Show the error and next steps rather than bypassing GitHub restrictions. |

### Safety boundaries

RepoNexa does not force-push, rewrite committed history, silently discard project files, bypass repository permissions, or execute commands generated by an AI model. It can create local commits and change staging state; if a push stops, those commits may remain locally.

Credential detection is heuristic, not a complete security audit. Review sensitive data, datasets, API keys, and personal information yourself. Ordinary Git files at or above 100 MiB are blocked instead of silently excluded; use Git LFS separately when appropriate.

Not every Git error can be safely repaired automatically. Existing repository hooks, merge/rebase state, unresolved conflicts, and GitHub policies still apply.

### GitHub contribution attribution

GitHub sign-in authorizes repository access; it does not determine the author recorded in Git commits. RepoNexa now supports an explicit identity for each push and displays the effective author during project inspection and execution. The optional **Use my GitHub identity** control reads the signed-in GitHub CLI account and autofills an ID-based noreply address; users can verify or replace that address before publishing. Enter the name and email connected to your GitHub profile, or copy your GitHub-provided noreply address from [Settings → Emails](https://github.com/settings/emails). Both fields are required for a per-push override; your existing Git configuration is unchanged.

Commits already made with another author's email are not retroactively reassigned. RepoNexa never rewrites Git history to alter attribution. Eligible commits may take up to 24 hours to appear in the contribution graph. See [GitHub's contribution troubleshooting guide](https://docs.github.com/en/account-and-profile/how-tos/contribution-settings/troubleshooting-missing-contributions).

## Optional AI guidance

RepoNexa's normal push pipeline is deterministic and works without an LLM or API key.

To receive AI explanations, install [Ollama](https://ollama.com/) and download a local model. After an error, click **AI explain error**. RepoNexa sends a redacted error message to a local Ollama endpoint at `127.0.0.1:11434`, not your project source. It selects an installed non-cloud model and returns advisory guidance only.

```mermaid
flowchart TD
    Error["Git operation error"] --> Rules["Offline rule-based advice"]
    Error --> Redact["Redact diagnostic text"]
    Redact --> Ollama["Optional local Ollama model"]
    Ollama --> Advice["Plain-English explanation"]
    Rules --> User["Developer reviews next step"]
    Advice --> User
```

## Architecture

```mermaid
flowchart LR
    UI["Local web dashboard<br/>HTML · CSS · JavaScript"] <--> API["Loopback HTTP API<br/>Python standard library"]
    API --> Engine["Deterministic Git engine"]
    Engine --> Git["Native Git subprocesses"]
    Git --> Remote["GitHub repository"]
    API --> Picker["Windows folder picker"]
    API --> Advisor["Diagnostic advisor"]
    Advisor -. "Optional" .-> AI["Local Ollama"]
```

| Layer | Implementation |
| :--- | :--- |
| Frontend | HTML5, CSS3, vanilla JavaScript; responsive light and dark themes |
| Backend | Python standard-library HTTP server, loopback binding, session token, origin checks |
| Git operations | Native Git subprocesses with explicit arguments |
| Optional AI | Local Ollama HTTP interface with redacted diagnostic input |
| Test suite | Python unittest, temporary bare Git repositories, optional Chromium browser integration |

<details>
  <summary><strong>Project structure</strong></summary>

```text
RepoNexa/
├── app.py                # Local web server and operation orchestration
├── engine.py             # Repository validation and Git pipeline
├── diagnose.py           # Rule-based and local AI explanations
├── picker.py             # Native folder selection
├── web/
│   ├── index.html        # Dashboard layout
│   ├── styles.css        # Responsive design system
│   ├── app.js            # Interactive workflows and live status
│   └── logo.svg          # Brand icon
├── docs/                 # Product website, interactive demo, branding and dashboard previews
├── tests/                # Engine, diagnostics, HTTP and browser tests
├── TEST_RESULTS.txt      # Recorded automated test results
├── setup.bat             # Optional prerequisite installation
└── start.bat             # Windows launcher
```

</details>

## Testing

**26 automated tests passed** in the build environment, including:

- Initial and repeated pushes to disposable bare Git repositories.
- Remote-ahead synchronization, unrelated histories, merge conflicts, and deletion protection.
- Incorrect remote destinations, credential patterns, and large-file detection.
- HTTP authorization, origin restrictions, API validation, and the browser-driven push workflow.
- Explicit Git author/committer identity overrides, identity preview, missing identity validation, and GitHub CLI identity autofill.
- Mocked local AI adapter behavior, without reliance on a cloud model.

Run the test suite locally:

```bash
python -m unittest discover -s tests -v
```

The hosted product demo was separately tested in Chromium for successful publishing simulation, compatible remote recovery, safe conflict/credential stops, reset behavior, and mobile layout.

The real browser integration test uses optional Playwright and Chromium development tooling; the core publishing app does not need these dependencies.

### Live GitHub validation

RepoNexa was used to publish its own v2.0 source code to this repository. The application completed all five stages and verified that the remote commit matched the local HEAD.

- **Repository:** `Likesh1235/RepoNexa`
- **Branch:** `main`
- **Verified release:** [`9c2e54e`](https://github.com/Likesh1235/RepoNexa/commit/9c2e54e46e2ca48d2ff2eb1f10d39b65b990e98d)
- **Evidence:** [Automated test results](TEST_RESULTS.txt)

Windows folder-picker behavior and real Ollama inference still require additional Windows-device validation.

## Roadmap

Potential next steps, not features claimed in the current release:

- [ ] Native Windows installer and packaged executable
- [ ] Multi-repository workspace and persistent activity history
- [ ] Interactive conflict review and recovery preview
- [ ] GitHub pull-request workflow and branch management
- [ ] Expanded credential detection and integration test coverage

## Author

**Likeshkanna S** · [GitHub @Likesh1235](https://github.com/Likesh1235)

Built as an applied AI and developer-tooling project, exploring how deterministic automation and optional AI guidance can make practical engineering workflows safer and easier to use.

---

<p align="center">
  <img src="web/logo.svg" width="40" alt="RepoNexa logo"><br>
  <strong>RepoNexa</strong><br>
  <sub>Less Git friction. More time to build.</sub>
</p>
