# Viral Coach

A Windows desktop app for finding short YouTube videos worth studying. Review up to five picks, see the words they matched and compare each video's reported views with up to five earlier uploads from the same channel. Optional Telegram delivery is separate from the desktop app.

**Private review build.** Start with the offline example. No account, extra package or network connection is needed for it. You can track your own posts on any platform with local entries and CSV imports. Automatic social account sync is outside this version.

## Try it in a minute

1. Extract the entire ZIP into a writable folder. Double-click **Start Viral Coach.cmd**. Leave the console window open. You need Python 3.12 or newer with Tcl/Tk. If necessary, use the [Windows Python installer](https://www.python.org/downloads/windows/).
2. Select **Run demo**. With the shipped filters you should see **Demo passed**, five fictional picks and one simulated delivery across two starts. The date belongs to your last explicit check.
3. Select a title. The expanded row shows the matching word, where it appeared, the date in UTC, duration and previous view counts. **Message preview** shows the simulated digest. The demo has no public links. Choose **Why #5** to compare the last pick with the next eligible video.
4. Try **Settings**. Change the number of picks to two. **Save filters as…** keeps a named copy locally. **Save & run demo** applies your edits. Loading a saved search leaves your daily time unchanged. **Reset filters** restores the shipped search fields before saving.
5. Open **AI handoff** to preview and copy a small diagnostic report. Give your assistant the original ZIP and that report. Keep your working folder private.

Use Ctrl+1 through Ctrl+5 to switch screens and Escape to return to Finder. Demo.cmd runs the same offline check from a console. A pass with fewer picks means the delivery check worked with your current filters.

## Track your own posts

1. Open **My accounts**. Choose Instagram, TikTok or YouTube, or type a different platform. Enter a handle or private nickname. You can track several accounts per platform. No sign-in is needed.
2. Enter a short post label, the time in UTC and the total views shown for that post. Use the same label when checking again. The time field starts at the moment you opened the form. Check it before saving.
3. Alternatively, choose **Import CSV** for one account. Prepare a small UTF-8 spreadsheet with exactly these three columns. A complete platform export needs to be reduced to this format first.

    ```csv
    post,utc,views
    Reel 1,2025-02-01 09:00,200
    Reel 1,2025-02-01 12:00,500
    Reel 1,2025-02-01 13:00,750
    ```

4. The first interval gained 300 views in three hours, or 100 per hour. The next gained 250 in one hour. Compare pace within a post. **Undo latest** removes its newest reading. Identical repeats are skipped. Conflicting counts for one minute stop the whole import. CSV limit is 500 KB.
5. Open **Preview AI report** to check what you would share. **Copy numbers** copies a report about this account only. Post numbers correspond to the current screen. Names, labels and dates stay out. Ask your assistant which post sped up and what to measure next.

Keep this folder outside cloud sync. Use a private Windows sign-in. **Remove account** deletes that local profile and its readings. Read [privacy limits](PRIVACY.md) before sharing.

## How it selects videos

Each title or description must contain one of your search terms. A channel's other videos cannot supply a match. The default filters cover seven days, at least 10,000 views and channels with 1,000 to 500,000 subscribers. One video per channel, ordered by reported views. A missing number stays unknown. If no picks qualify, widen your view or subscriber filters and check your terms.

Connected mode reads the documented uploads playlist and limits results to non-broadcast videos up to 180 seconds. **Shorts status is unknown.** Use **YouTube** to open a real result. Expand **Why** for **Copy link** and **Watch alternative** when another eligible channel is available. Ties favor newer uploads, then video ID. Repeat the preview in a later UTC hour to see another reading if the same video returns. Each row shows up to three observations. The earlier uploads are context and can be different ages. Longer or unavailable videos do not contribute to the visible history. Leave score_mode off. See [review notes](TRIAL.md) for limits.

## Optional private connection

Read [Privacy and terms](PRIVACY.md) before setup. Only the owner may accept terms or create credentials. Use one YouTube Data API v3 project and one key restricted to that service, plus a private Telegram bot. Approve tzdata for time zones and keyring for Windows Credential Manager before installing. In PowerShell from the extracted folder, use your Python 3.12+ interpreter to create the environment.

    py -3.12 -m venv .venv
    $python = '.\.venv\Scripts\python.exe'
    & $python -m pip install tzdata keyring
    & $python setup.py
    & $python run.py check
    & $python run.py preview

For another installed version, substitute its launcher version or the full path to python.exe. Setup asks for local preferences and any additional language terms. Press Start in your bot's private chat. Enter credentials only at the hidden prompts. Check the recipient before confirming. Older separate credential entries are ignored. Repeat setup after upgrading from that version.

Reopen the desktop app after setup. **Connections** shows missing requirements, checks access and offers a read-only preview. Both actions contact the platforms. Preview consumes quota and refreshes local tracking. Review five results manually before any delivery. The app never posts from a button.

## Optional daily delivery

Run **& $python run.py send** only when you want a real message. It is due at or after your configured hour. For scheduled use, match Windows time to the configured zone. Preview registration first.

    powershell.exe -NoProfile -File .\Schedule.ps1 -WhatIf
    powershell.exe -NoProfile -File .\Schedule.ps1

The second command asks for confirmation. Use the same signed-in Windows account. Pause by disabling Viral Coach Finder in Task Scheduler. Change the task trigger if you change the daily time. Missed days are skipped except for today. Check Telegram after an uncertain send. The app reserves the slot to prevent repeats.

## Files and support

The root TOML files are clean defaults. Personal edits use data/settings.toml. To keep or block channels, copy channels.toml to data/channels.toml and edit its lists of UC identifiers. Blocking takes priority. Never commit data/ or credentials.

[Review checklist](TRIAL.md) · [Assistant guide](AI-INSTRUCTIONS.md) · [Developer guide](CONTRIBUTING.md) · [Changes](CHANGES.md)
