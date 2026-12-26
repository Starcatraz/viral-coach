# Private review checklist

## First run

1. Extract a clean ZIP. Before any demo, status should contain last_demo=null. No data folder should exist.
2. Open Start Viral Coach.cmd and select Run demo. Expect five fictional picks and one simulated delivery across two starts. Open the first title. It should match Bitcoin in the title and show previous view counts. Check all five in Message preview.
3. Change the number of picks to six. Save should explain the limit and leave the previous file intact. Try two, save a named filter and apply. Restart and confirm two picks. Restore the default filters. A saved set must leave the delivery time alone.
4. Compare AI handoff with python -B run.py status --json. Look for counts and readiness codes. No search names, titles, personal data or credentials should appear.
5. Review the Connections page without live access. Preview and check should be unavailable until local setup is complete. Review [privacy](PRIVACY.md) and [the offline regression suite](CONTRIBUTING.md).

## Product research

| Reference | What informed the review |
| --- | --- |
| [vidIQ Outliers](https://support.vidiq.com/en/articles/9660010-outliers) | Filtered discovery and a direct route to the source video. |
| [1of10](https://1of10.com/outliers) and [YouTube Studio Trends](https://support.google.com/youtube/answer/11962757?hl=en) | Reusable filters and search terms for recurring research. |
| [FreeTube](https://github.com/FreeTubeApp/FreeTube) and [Postiz](https://github.com/gitroomhq/postiz-app) | Local preferences and explicit scheduling controls. |
| [yt-cli](https://github.com/ghchinoy/yt-cli) and [YouTube Analytics Dashboard](https://github.com/not-a-real-engineer/youtube-analytics-dashboard) | Separate human and structured reports, fictional examples and clean source distribution. |

These projects were references. No third-party project code or assets were imported. The finder uses [documented uploads](https://developers.google.com/youtube/v3/docs/channels#contentDetails.relatedPlaylists.uploads) and the [platform guidance on reported metrics](https://developers.google.com/youtube/terms/developer-policies-guide). It cannot confirm Shorts format through duration alone.

## Outstanding before a public release

- Select an open-source license and a public support contact. Review the scope of API access, storing or sharing results in Telegram, policy disclosures, retention while offline and deployment of user-supplied API keys against the current provider terms. Do not treat this private review as platform approval.
- On an owner-authorized Windows PC, verify setup, credential storage, preview, five source links and private chat identity. Verify real message delivery over seven mornings and actual costs below 1,000 ordinary units per day. The [quota table](https://developers.google.com/youtube/v3/determine_quota_cost) counts searches separately.
- Check Task Scheduler sign-in, time changes and catch-up with the owner's permission. The automated test suite uses synthetic inputs.
- Keep scoring disabled pending [explicit approval](https://developers.google.com/youtube/terms/derived-metrics-policy). The weekly coach requires a separate product decision.
