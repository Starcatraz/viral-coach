# Privacy and terms

The offline example uses fictional data. A manual check saves its UTC time, result, counts and no-send flag in data/last-demo.json. Personal filters, saved searches and previous settings copies stay in data/ until removed. AI handoff copies the displayed status only when requested. Clipboard history may retain that text. No AI service is contacted.

Connected mode uses YouTube API Services. By using these features you agree to the [YouTube Terms of Service](https://www.youtube.com/t/terms). Review [Google's Privacy Policy](https://policies.google.com/privacy), [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies) and [Telegram privacy](https://telegram.org/privacy). The owner must affirm consent during setup or in the Video search key dialog. Declining leaves the fictional trial available.

Search words, language filters and metadata requests go to YouTube. Public video and channel IDs, titles, durations, dates, subscriber and view counts, filter matches and send times are stored in data/coach.sqlite. Descriptions are matched in memory. The Video search screen requests public preview images directly from i.ytimg.com for eligible results. The app keeps those images, like counts and comment counts in memory. It does not download footage or read browser cookies. Clicking Watch or Open YouTube opens the browser, which may have its own sign-in and history. Connected starts remove channel and video rows last fetched at least 29 days ago. Cleanup cannot run while the PC is off. Four weekly backups exclude YouTube tables. Run records, local settings, usage counters and completion logs stay until removed.

**Video search** uses a separate YouTube key for this session only. The owner must confirm a search. A refresh reuses the key. Forget key clears the screen and drops the app's reference. The installed version stores data under %LOCALAPPDATA%/ViralCoach/data. Uninstall leaves data in place. To remove it, close the app and delete that folder after saving any records you want to keep.

For optional command-line delivery in the source version, Windows Credential Manager holds one connection under viral-coach. Telegram receives setup and check requests. Delivery shares the chosen titles, counts and links in the confirmed private chat. Messages can remain there independently of local cleanup. The app cannot purge those copies. Real previews are displayed locally and are excluded from AI handoff.

To stop use, disable and remove Viral Coach Finder in Task Scheduler, remove viral-coach entries in Credential Manager, clear the private chat and remove the local folder and backups. Revoke the key and bot token with the providers. Review [Google account permissions](https://security.google.com/settings/security/permissions) separately. Removing local data also removes duplicate protection.

For general privacy questions, [contact the maintainers through GitHub Issues](https://github.com/Starcatraz/viral-coach/issues). Issues are public. Keep keys, reports, personal data and working files out of them. The maintainers cannot access or delete records on your PC.

## Preview links

Only **Show previews** or **Try two NASA videos** requests public video titles, channel names and thumbnails from YouTube for this screen. This uses YouTube's oEmbed service and image server. It sends only a reconstructed YouTube watch address for each video, without pasted tracking parameters. No API key or account is used. The app keeps this page in memory and does not save these previews to its database, search list or reports. The watch address can still reveal an unlisted video. Use public links only. Copy link places that address on your clipboard.

## My accounts

Use a nickname if you prefer. This screen stores only platform names, handles or aliases, post labels, UTC times and total views in data/accounts.dpapi. The app encrypts this file with [Windows data protection](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) under the current sign-in. It refuses a plaintext fallback. This protection does not isolate data from other programs or assistants running with your Windows permissions. Keep the folder off shared or synced drives. Encryption here applies to the account file only. Ordinary preferences, receipts and the public YouTube cache are separate.

The account screen makes no platform requests. It uses no social password, API token, browser session or AI connection. CSV files remain wherever you put them. The app does not manage those files, OS backups or external copies. Remove an account to drop its local entries. Removing the whole file when the app is closed removes all profiles. Moving the encrypted file to another PC may leave it unreadable.

The optional post report shows numbers from the selected account. Post numbers, totals, interval lengths and rates may still be identifying. Only Copy numbers places it on the clipboard. [Clipboard history and sync](https://support.microsoft.com/en-us/windows/using-the-clipboard-30375039-ce71-9fe4-5b30-21b7aab6b13f) and any assistant you paste into are outside the app's control. For a fully local workflow, leave the report on screen or use a trusted offline assistant with clipboard sync disabled.

Connected YouTube reads also keep the most recent reported view count per video per UTC hour. The app records each first pick time and total for follow-up. Individual readings and first pick records expire at 29 days on connected cleanup and are excluded from the weekly backups. The digest identifies the first excluded channel and its reported views when present.
