"""Fictional API responses for the offline finder. No real URLs or credentials."""

from datetime import timedelta

NAMES = [
    "Block Notes",
    "Numbers at Noon",
    "Pocket Ledger",
    "Small Models",
    "Ether Weekly",
    "Market Sketch",
    "Quiet Desk",
    "Garden Tips",
    "Empty Feed",
    "Long Break",
]
TOPICS = [
    "Bitcoin",
    "Stocks",
    "Payments",
    "AI tools",
    "Ethereum",
    "Investing",
    "Crypto",
    "Flowers",
    "AI tools",
    "Fintech",
]
TITLES = [
    "Bitcoin fees explained in 30 seconds",
    "How earnings move a stock",
    "What happens after you tap to pay?",
    "Can an AI agent plan a train trip?",
    "Ethereum staking in plain words",
    "Investing for a first paycheck",
]


def sample_readings(now):
    """Two earlier scans. The sixth video is gaining more views than the fifth."""
    for i, pair in enumerate(
        (
            (212000, 315000),
            (64400, 73000),
            (52000, 70200),
            (30200, 47000),
            (39700, 40800),
            (1800, 5100),
        )
    ):
        for hours, count in zip((12, 6), pair):
            yield f"demo{i:02}00000", (now - timedelta(hours=hours)).isoformat(), count


def cid(i):
    return f"UC{i:022}"


def channel_row(channel_id):
    index = int(channel_id[2:])
    return {
        "id": channel_id,
        "snippet": {"title": NAMES[index]},
        "statistics": {"subscriberCount": "22000"},
        "contentDetails": {"relatedPlaylists": {"uploads": f"sample-uploads-{index:02}"}},
    }


class Sample:
    def __init__(self, now):
        self.now = now
        self.missing = set()

    def __call__(self, resource, params):
        if resource == "search":
            return [{"snippet": {"channelId": cid(i)}} for i in range(len(NAMES))]
        if resource == "channels" and "forHandle" in params:
            return [{"id": cid(0)}]
        if resource == "channels":
            return [channel_row(k) for k in params["id"].split(",")]
        if resource == "playlistItems":
            i = int(params["playlistId"].removeprefix("sample-uploads-"))
            if i in self.missing:
                return None
            if i == 8:
                return []
            return [
                {"contentDetails": {"videoId": f"demo{i:02}{j:05}"}}
                for j in range(min(20, params["maxResults"]))
            ]
        if resource == "videos":
            return [self.video(k) for k in params["id"].split(",")]
        raise ValueError("Unknown sample resource")

    def video(self, k):
        i, j = int(k[4:6]), int(k[6:])
        age = 40 + j if i in (6, 9) else 1 + i % 3 + 2 * j
        headline = j == 0 and i < 6
        title = TITLES[i] if headline else TOPICS[i] + " update"
        views = (
            [412000, 96200, 75800, 58100, 41200, 18000][i] if headline else 9100 - j * 103 + i * 67
        )
        if j == 19:
            title, views = "Too long", 920000
        return {
            "id": k,
            "snippet": {
                "channelId": cid(i),
                "title": title,
                "description": TOPICS[i],
                "publishedAt": (self.now - timedelta(days=age)).isoformat(),
                "liveBroadcastContent": "none",
            },
            "statistics": {"viewCount": str(views)},
            "contentDetails": {"duration": "PT181S" if j == 19 else "PT34S"},
        }
