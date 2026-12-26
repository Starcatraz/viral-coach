# 0004. Separate public discovery from owner measurements

The finder needs dated view totals to explain a shortlist. Save at most one observation per tracked video per UTC hour in view_readings and apply the same cleanup and backup exclusions as other public data. Existing databases gain the table on opening. Do not backfill readings from upload times. Keep scores disabled by default. No additional API requests are needed.

My accounts is independent. Windows protects the single versioned JSON file with current-user DPAPI. Fail closed on unreadable data. Write a temporary encrypted file exclusively, compare against the last read and replace only when unchanged. A leftover accounts.dpapi.tmp after a crash can block saves. Close all instances and move that encrypted temporary file aside before retrying. Capacity is 2 MB. Avoid syncing working folders.

Owner-entered cumulative counts support a within-post comparison. CSV validation completes before the encrypted save. Post numbers are local to one report and can change after removal. The assistant receives a report only through an explicit user action. There is no general account command, remote authorization, background access or automatic transfer into the finder.
