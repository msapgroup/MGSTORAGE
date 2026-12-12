<p align="center"><img src="native/mg.png" width="100" alt="MG shield"></p>
<h1 align="center">MG Storage</h1>
<p align="center">Automatically save GitHub Actions builds to your own storage, back them up to a secondary drive, or archive them on a NAS.</p>
<p align="center"><strong><a href="https://github.com/msapgroup/MGSTORAGE/releases/download/v1.6.3/MGStorage-Setup-1.6.3-x64.exe">Download MG Storage 1.6.3 for Windows x64</a></strong> · <a href="https://github.com/msapgroup/MGSTORAGE/releases">Releases</a> · <a href="BUILD.md">Build from source</a></p>

## Why use MG Storage?

Imagine a customer calls after an update and you need the exact installer that worked last month. If the only copy was a GitHub Actions artifact and it has expired, you may have to rebuild it. **MG Storage saves a copy while it’s still available**, so you can find that installer on your own drive when you need it.

GitHub Actions artifacts are files a workflow saves after a run, such as installers, test reports or packaged apps. MG Storage is useful if you build software regularly, support multiple customers or manage several repositories.

- **Keep a known working version.** Mark an important build as **Saved** so routine cleanup leaves it alone.
- **Collect builds without signing in.** Schedule a dedicated Windows PC to check several repositories and skip duplicate downloads.
- **Control disk space.** Keep recent builds close at hand and move older ones to a second drive or NAS. MG Storage verifies the archived copy before deleting the local ZIP.
- **Reduce the need for long GitHub retention.** Once you’ve verified your local copies and backups, you can shorten artifact retention in your source workflows. Make sure the PC syncs often enough to collect builds before they expire.

**Example setup** — Check every two hours, keep 30 days of builds on an external drive, and offload older ZIPs to a NAS. Pin the installer currently deployed at each customer site.

MG Storage uses read access. It leaves GitHub’s copies and billing settings unchanged. It archives workflow artifacts separately from your repository’s source code and GitHub Releases.

## Default login

| New installation | Value |
| --- | --- |
| Username | `admin` |
| Password | `mgstorage` |

**Change this public default immediately** under **System → Change password**. Use at least 12 characters. MG Storage requires the change after 48 hours. Use your existing password after an upgrade.

[Install](#install) · [Storage](#storage) · [GitHub](#github) · [Builds](#builds) · [Retention](#retention) · [Backups](#backups) · [System tray](#system-tray) · [System](#system) · [Troubleshooting](#troubleshooting)

## Dashboard

Check free space, the last sync and whether the Windows service is running. Select **Local retention** to control how long downloads stay on this PC.

![Dashboard showing the next sync, archive rule and last download results](docs/images/dashboard.png)

*Screenshots show the 1.6.3 desktop interface running with example data and simulated Windows services. Larger fonts and highlighted controls help identify the steps. Windows styling may differ.*

> MG Storage downloads available Actions artifacts. It leaves the originals on GitHub. Local cleanup does not reduce GitHub storage usage. Manage artifact retention in each source repository separately.

## Install

1. Download the x64 setup file above. The installer includes Python and the Windows service. No separate Python installation is needed.
2. Check the installer against the SHA-256 below. The installer is unsigned. Only run a trusted download.
3. Run setup as a Windows administrator. Open **MG Storage Service Console** from Start on the PC that will store your builds.
4. Sign in with the [default login](#default-login), change the password, then select a build drive.

```powershell
Get-FileHash .\MGStorage-Setup-1.6.3-x64.exe -Algorithm SHA256
```

Expected SHA-256 is `c6c06d4866d50637c3a96e3036e0df2d40755795b5d8cff231611365d3ca20e6`.

![First sign-in with the admin username](docs/images/login.png)

## Storage

Connect the drive and select **Rescan drives**. Check the volume label and free space, select **Build drive**, then **Save drive settings**. Downloads go into the drive’s `MGStorage` folder. Choose a separate **Optional backup drive** if needed. Use **Grant service access** for NTFS folders the service cannot write to.

![Storage showing separate build and backup volumes](docs/images/storage.png)

## GitHub

1. Open [GitHub fine-grained tokens](https://github.com/settings/personal-access-tokens/new). Name the token, choose an expiration date and select the resource owner.
2. Limit access to the repositories you need. Under **Repository permissions**, set **Actions** to **Read-only**. Generate the token and paste it into MG Storage. Keep it out of screenshots, logs and issues.
3. Enter comma-separated names such as `portal, reports, team/desktop`. Short names use your GitHub login. Include the owner for organization projects. Select **Test and connect**. Alternatively, **Add all repositories** discovers owned repositories visible to the token.
4. Select **Sync all**. Review each result in the list. Double-click a row for details.
5. Choose an interval in minutes, a daily local time or manual sync. Click **Save schedule**.

![GitHub tab showing three sample repositories and a 120-minute schedule](docs/images/github.png)

**Disconnect** pauses sync and keeps the token. **Reconnect** verifies it. **Delete selected** removes entries from the sync list and leaves GitHub repositories and downloaded files intact. **System → Forget GitHub token** removes the saved credential from this installation.

## Builds

Open **Builds → Open build folder** to find the downloaded ZIPs. Select a build and click **Toggle permanent keep**. The **Saved** label means the local cleanup rule skips that ZIP. Toggle again to remove protection.

![Build list with one permanently saved ZIP](docs/images/builds.png)

## Retention

Open **Dashboard → Local retention**. Choose **Keep all** or an age from 1 to 365 days. Review the rule before selecting **Save retention**.

| Rule | What happens at the hourly cleanup |
| --- | --- |
| Keep all | All local builds stay on disk. |
| Age selected, offload unchecked | Expired, unpinned tracked ZIPs are permanently deleted locally. |
| Age selected, offload checked | MG Storage verifies the archive using SHA-256 before removing the local copy. If verification or transfer fails, the local file stays for retry. |

Choose another drive or an existing network folder such as `\\NAS\Backups`. Archives go under `MGStorage\Archive`. For network storage, supply an account with access to the folder if required. Save and choose **Test saved destination**. This tests your desktop login. Check the next cleanup result to confirm unattended access.

![Offload enabled with a 30-day retention period and a network destination](docs/images/retention.png)

## Backups

Use **Back up builds now** to copy builds and settings to `MGStorage\Backup` on the second drive. Enable daily backup for 02:00 local time. Existing ZIPs are skipped. Retention does not prune these backups.

**Export settings** saves a portable JSON file. Keep a copy off the PC. The app also retains seven prior settings copies locally. **Restore settings** restores the selected drives, repositories and schedule, pauses a saved GitHub connection and resets cleanup to **Keep all**. Verify the drives, reconnect GitHub and review retention. Passwords and tokens are excluded from exports.

![Backup controls for settings, daily copies and manual backups](docs/images/backups.png)

## System tray

Click **Minimize (–)** to hide the console from the taskbar while the current sync continues. Look for the MG shield beside the clock or under **Show hidden icons**.

| To do this | Use this control |
| --- | --- |
| Restore the console | Click the MG shield, right-click it and choose **Open MG Storage**, or open the Start menu shortcut again. |
| Exit the desktop console | Right-click the shield and choose **Exit desktop**, or click **X** in the window. Closing the signed-in console cancels the active sync. |
| Stop scheduled work | Open **System → Stop** to stop the Windows service. Exiting the desktop alone leaves the service running. |

Minimizing keeps your session signed in. Lock Windows when leaving the PC unattended.

## System

Choose **Automatic at boot** and **Start** for scheduled sync while signed out of Windows. Closing the signed-in desktop cancels an active sync. The service resumes on its next schedule. **Stop** stops the service.

For upgrades, export settings and download the newer installer. Select **Install update** and choose the trusted setup file, or close the console and run setup over the existing installation. **Do not uninstall first.** Reopen the app and verify the version, saved token status, schedule and service.

![Service status, startup controls, password and update options](docs/images/system.png)

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Empty token box | If the label says **Token saved**, leave it blank. If offered, select **Recover previous token**, verify the account and choose **Reconnect**. Otherwise enter a new token. |
| Missing repositories or HTTP 403 | Check the token owner, expiration, repository selection, organization approval and Actions read access. |
| Waiting for drive | Reconnect the original volume and rescan. Check available space and service access. |
| No new ZIPs | Check for available, unexpired artifacts and review duplicates in the latest sync results. |
| Service stays idle | Check **System → Service log**, the saved schedule and GitHub connection. Run **Test GitHub network** to check connectivity. |

[Report an issue](https://github.com/msapgroup/MGSTORAGE/issues) with the version and redacted error message. Remove tokens, passwords and private paths.

[Powered by MSAPGROUP LLC](https://msapgroupllc.com) · [License](LICENSE)
