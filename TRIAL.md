# Private review checklist

## First run

1. Extract a clean ZIP. Before any demo, status should contain last_demo=null. No data folder should exist.
2. Open Start Viral Coach.cmd and select Run demo. Expect five fictional picks and one simulated delivery across two starts. Open the first title. It should match Bitcoin. Expand Counts and timing to see earlier views. Check all five in Message preview.
3. Change the number of picks to six. Save should explain the limit and leave the previous file intact. Try two, save a named filter and apply. Restart and confirm two picks. Restore the default filters. A saved set must leave the delivery time alone.
4. Under AI handoff, expand Preview report for technical help and compare it with python -B run.py status --json. Look for counts and readiness codes. No search names, titles, personal data or credentials should appear.
5. Review the Connections page without live access. Preview and check should be unavailable until local setup is complete. Review [privacy](PRIVACY.md) and [the offline regression suite](CONTRIBUTING.md).

6. Open **Why #5** in the default example. Ether Weekly leads on total views. Compare the final six hours of the displayed readings with Market Sketch. The latter is gaining faster despite ranking sixth.
7. Import the README example into a fictional account. Expect 100 then 250 views per hour. Reopen the app. Confirm only the selected account contributes to its optional report, the regular diagnostic is unchanged and local removal works.

## Product research

| Reference | What informed the review |
| --- | --- |
| [vidIQ Outliers](https://support.vidiq.com/en/articles/9660010-outliers) | Filtered discovery and a direct route to the source video. |
| [1of10](https://1of10.com/outliers) and [YouTube Studio Trends](https://support.google.com/youtube/answer/11962757?hl=en) | Reusable filters and search terms for recurring research. |
| [FreeTube](https://github.com/FreeTubeApp/FreeTube) and [Postiz](https://github.com/gitroomhq/postiz-app) | Local preferences and explicit scheduling controls. |
| [yt-cli](https://github.com/ghchinoy/yt-cli) and [YouTube Analytics Dashboard](https://github.com/not-a-real-engineer/youtube-analytics-dashboard) | Separate human and structured reports, fictional examples and clean source distribution. |

These projects were references. No third-party project code or assets were imported. The finder uses [documented uploads](https://developers.google.com/youtube/v3/docs/channels#contentDetails.relatedPlaylists.uploads) and the [platform guidance on reported metrics](https://developers.google.com/youtube/terms/developer-policies-guide). It cannot confirm Shorts format through duration alone.

## What would count as a better growth signal?

[vidIQ](https://support.vidiq.com/en/articles/108672-what-is-vph-views-per-hour) describes views per hour. [1of10](https://1of10.com/outliers) compares a channel with its own history. [YouTube charts](https://support.google.com/youtube/answer/7239739?hl=en) also consider age and where views come from. [TrendLearner](https://arxiv.org/abs/1402.2351) studies popularity trajectories. None of this validates the accuracy of this finder on current Shorts.

For owner-supplied observations, record comparable post ages, for example 6, 12 and 24 hours. Compare the early change in pace with total views at 12 hours, then check which approach picks more of the posts gaining the most views from hour 12 to 24. Keep later posts separate from those used to choose the rule. Report missing readings and compare within a platform. The public finder shows raw observations, with no new automatic predictions or rate-based ranking.

## Outstanding before a public release

- Select an open-source license and a public support contact. Review the scope of API access, storing or sharing results in Telegram, policy disclosures, retention while offline and deployment of user-supplied API keys against the current provider terms. Do not treat this private review as platform approval.
- On an owner-authorized Windows PC, verify setup, credential storage, preview, five source links and private chat identity. Verify real message delivery over seven mornings and actual costs below 1,000 ordinary units per day. The [quota table](https://developers.google.com/youtube/v3/determine_quota_cost) counts searches separately.
- Check Task Scheduler sign-in, time changes and catch-up with the owner's permission. The automated test suite uses synthetic inputs.
- Keep scoring disabled pending [explicit approval](https://developers.google.com/youtube/terms/derived-metrics-policy). The weekly coach requires a separate product decision.

## Desktop packaging checks

Check the Windows installer without Python on PATH. Select Edit search, Start fresh, enter two unrelated keywords, expand Search limits, set 15 results per phrase, 12 uploads per channel and eight picks, then save. Ensure the search estimate is 30 and the previous preset can be restored. Canceling the masked key dialog should leave the app offline. The installed app has no Telegram setup or sending interface.

An authorized live test still needs the owner's restricted YouTube API key. Verify the thumbnail, actual watch destination, language, topic and eligibility for each selection, including an unavailable image. Reopen the app and check it asks for the key again. Compare the follow-up table after an additional day. Check the Windows desktop and Start menu shortcuts at the normal install location and confirm that removing the app preserves private user data.
