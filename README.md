# Viral Coach

A Windows desktop app for finding short YouTube videos worth studying. Review up to 20 live picks, see the words they matched and compare each video's reported views with up to five earlier uploads from the same channel. Optional Telegram delivery is separate from the desktop app.

**[Download Viral Coach for Windows (64-bit)](https://github.com/Starcatraz/viral-coach/releases/download/v0.4.2/Viral-Coach-Setup-0.4.2.exe)** · [Release notes and checksum](https://github.com/Starcatraz/viral-coach/releases/tag/v0.4.2) · [MIT license](LICENSE)

Start with **Explore → Preview links → Try two NASA videos** to see real videos without a key. **Offline demo** uses fictional examples. Track your own posts on any platform through local entries and CSV imports. Automatic discovery covers YouTube only.

## Start with the Windows installer

Run **Viral-Coach-Setup-0.4.2.exe** on 64-bit Windows. This early release is unsigned, so Windows may show a warning. Check the download source and checksum before running it. The installer includes Python and adds desktop and Start menu shortcuts. Uninstall through Windows Installed apps. Local data remains under %LOCALAPPDATA%/ViralCoach/data. The source ZIP and installed app use separate settings.

1. In **Explore**, type any topic or choose an illustrated suggestion. **Open YouTube** opens the first phrase in your browser. No key needed.
2. For a thumbnail and watch link without a key, choose **Preview links**. Paste up to five public YouTube links and select **Show previews**, or choose **Try two NASA videos**. These are examples, separate from the ranking.
3. For a shortlist in the app, open **Setup & costs**. Enable [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com) in a Google Cloud project. In the same project's [Credentials](https://console.cloud.google.com/apis/credentials), create an API key and restrict it to YouTube Data API v3. Choose **Back to search → Find videos**. Enter the key only in the app, review the terms and select **Agree & search**. Choose **Forget key** or close the app when finished.
4. Select a thumbnail or the watch link to open YouTube. Use **Copy link** to share the address. **Why** explains a pick. **Counts and timing** shows the underlying readings and, after two or more observations, a chart. These are total views, not a forecast. **Offline demo** always uses five fictional examples. Try **Why #5**.
5. To get help, choose **Ask an AI**. Pick **See question**, then **Copy question** to paste into your assistant. Questions exclude your topics and account details. **Preview report for technical help** opens the separate diagnostic.

Viral Coach is free. [Google’s default allowance](https://developers.google.com/youtube/data/determine_quota_cost) is 100 search requests per project per day. The app limits itself to 30. Three phrases can use three requests in a single search. Limits reset at midnight Pacific time.

<details>
<summary>See the in-app setup guide</summary>

![The Google project, key and search steps in Viral Coach](docs/setup.png)

</details>

<details>
<summary>Save a topic, adjust search limits or check earlier picks</summary>

Choose **Edit search → Save search** to keep your current topics. Separate phrases with commas. Open **Saved searches → Save as…** for a named local copy. Save again to apply after loading. **Use examples** restores the example keywords and filters.

**Search limits** controls results per keyword (1–50), uploads per channel (10–50), daily searches (0–30) and live picks (1–20). Three keywords at 15 results each can return up to 45 search hits. A hit identifies a channel whose other uploads are checked separately. Zero daily searches stops discovery and still checks tracked channels. Up to 50 new channels can be checked per day.

Choose **Refresh picks** after a few hours. **Earlier picks** shows the first count and any observed 24, 48 and 72 hour follow-ups for the most recent 100 picks. Missing windows stay empty.

</details>

## Try the source ZIP

In the source version, **Video search** opens Explore and **AI handoff** opens Ask an AI. For thumbnails and live search on Windows, install Pillow and tzdata in the Python environment running the app. The Windows installer already includes both.

1. Extract the entire ZIP into a writable folder. Double-click **Start Viral Coach.cmd**. Leave the console window open. You need Python 3.12 or newer with Tcl/Tk. If necessary, use the [Windows Python installer](https://www.python.org/downloads/windows/).
2. Select **Run demo**. With the shipped filters you should see **Demo passed**, five fictional picks and one simulated delivery across two starts. The date belongs to your last explicit check.
3. Select a title. The expanded row shows the matching word, where it appeared, the date in UTC, duration and previous view counts. **Message preview** shows the simulated digest. The demo has no public links. Choose **Why #5** to compare the last pick with the next eligible video.
4. Try **Settings**. Change the number of picks to two. **Saved searches → Save as…** keeps a named copy locally. **Save & run demo** applies your edits. Loading a saved search leaves your daily time unchanged. **Use examples** restores the shipped search fields before saving.
5. Open **AI handoff** to preview and copy a small diagnostic report. Give your assistant the original ZIP and that report. Keep your working folder private.

Use Ctrl+1 through Ctrl+6 to switch screens and Escape to return to Finder. Demo.cmd runs the same offline check from a console. A pass with fewer picks means the delivery check worked with your current filters.

## Track your own posts

1. Open **My accounts**. Choose Instagram, TikTok or YouTube, or type a different platform. Enter a handle or private nickname. You can track several accounts per platform. No sign-in is needed.
2. Enter a short post label, the time in UTC and the total views shown for that post. Use the same label when checking again. The app fills in the current time when you save. For an earlier reading use **Past reading or spreadsheet**.
3. Alternatively, choose **Past reading or spreadsheet → Import CSV** for one account. Prepare a small UTF-8 spreadsheet with exactly these three columns. A complete platform export needs to be reduced to this format first.

    ```csv
    post,utc,views
    Reel 1,2025-02-01 09:00,200
    Reel 1,2025-02-01 12:00,500
    Reel 1,2025-02-01 13:00,750
    ```

4. The first interval gained 300 views in three hours, or 100 per hour. The next gained 250 in one hour. Compare pace within a post. **Undo latest** removes its newest reading. Identical repeats are skipped. Conflicting counts for one minute stop the whole import. CSV limit is 500 KB.
5. Open **Preview AI report** to check what you would share. **Copy numbers** copies a report about this account only. Post numbers correspond to the current screen. Names, labels and dates stay out. Ask your assistant which post sped up and what to measure next.

Keep this folder outside cloud sync. Use a private Windows sign-in. **Remove account** deletes that local profile and its readings. Read [privacy limits](PRIVACY.md) before sharing.

The private account page compares each post's latest pace when at least two posts have usable intervals. The comparison skips declining counts and intervals under an hour. With three or more other measured posts, it also shows the leading pace relative to their median. Different ages and dates matter. Always check the measurements.

## How it selects videos

The finder rotates through the selected terms and languages. The starter topics filter for channels that frequently cover the subject. Your custom terms allow a single relevant upload on a mixed channel. The same custom terms apply to each configured search language. A keyword is a literal word or phrase. Similar meanings and variants can be missed. The initial query sorts by total views and may overlook newly accelerating posts. Likes and comments appear when supplied and do not affect rank.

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
