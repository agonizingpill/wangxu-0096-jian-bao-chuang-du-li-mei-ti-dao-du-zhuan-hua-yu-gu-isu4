from .contracts import Segment

ARMS = ("baseline", "candidate")
EMPTY = {"impressions": 0, "clicks": 0, "mature_clicks": 0, "conversions": 0}


def smooth(counts):
    by_bucket = {(row["arm"], row["segment"]): row for row in counts}
    estimates = []
    for arm in ARMS:
        for segment in Segment:
            bucket = by_bucket.get((arm, segment), EMPTY)
            estimates.append({
                **bucket, "arm": arm, "segment": segment,
                "ctr": (bucket["clicks"] + 1) / (bucket["impressions"] + 10),
                "cvr": (bucket["conversions"] + 1) / (bucket["mature_clicks"] + 5),
            })
    return estimates


def expected(estimates):
    if not estimates:
        return {}
    return {
        arm: round(sum(row["ctr"] * row["cvr"] for row in estimates if row["arm"] == arm) / len(Segment), 8)
        for arm in ARMS
    }


def approval_blockers(estimates, policy):
    blockers = [
        f"{row['arm']}/{row['segment']} 需要至少 {policy['min_impressions']} 次完整曝光和 "
        f"{policy['min_clicks']} 次转化窗已成熟的点击"
        for row in estimates
        if row["impressions"] < policy["min_impressions"] or row["mature_clicks"] < policy["min_clicks"]
    ]
    summary = expected(estimates)
    if summary and summary["candidate"] <= summary["baseline"]:
        blockers.append("候选的分群等权预估订阅率未超过现用文案")
    return blockers
