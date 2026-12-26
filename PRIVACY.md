# Privacy and terms for private review

The offline example uses fictional data. A manual check saves its UTC time, result, counts and no-send flag in data/last-demo.json. Personal filters, saved searches and previous settings copies stay in data/ until removed. AI handoff copies the displayed status only when requested. Clipboard history may retain that text. No AI service is contacted.

Connected mode uses YouTube API Services. By using these features you agree to the [YouTube Terms of Service](https://www.youtube.com/t/terms). Review [Google's Privacy Policy](https://policies.google.com/privacy), [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies) and [Telegram privacy](https://telegram.org/privacy). The owner must affirm consent during setup. Declining leaves the fictional trial available.

Search words, language filters and metadata requests go to YouTube. Public video and channel IDs, titles, durations, dates, subscriber and view counts, filter matches and send times are stored in data/coach.sqlite. Descriptions are matched in memory. No footage, scripts, cookies or thumbnails are collected. Connected starts remove channel and video rows last fetched at least 29 days ago. Cleanup cannot run while the PC is off. Four weekly backups exclude YouTube tables. Run records, local settings, usage counters and completion logs stay until removed.

Windows Credential Manager holds one connection under viral-coach. Telegram receives setup and check requests. Delivery shares the chosen titles, counts and links in the confirmed private chat. Messages can remain there independently of local cleanup. The app cannot purge those copies. Real previews are displayed locally and are excluded from AI handoff.

To stop use, disable and remove Viral Coach Finder in Task Scheduler, remove viral-coach entries in Credential Manager, clear the private chat and remove the local folder and backups. Revoke the key and bot token with the providers. Review [Google account permissions](https://security.google.com/settings/security/permissions) separately. Removing local data also removes duplicate protection.

For privacy requests during private review, contact the person who supplied this copy. A public contact is required before distribution.
