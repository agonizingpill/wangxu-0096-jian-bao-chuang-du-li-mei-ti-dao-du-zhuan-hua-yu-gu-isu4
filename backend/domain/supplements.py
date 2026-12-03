"""迟到补报协议。

渠道的迟到事件通过既有三类事件接口收妥。新事件在同一事务内参与影响判定：
若它使某条仍未审核（queued/estimated）预估在任一 arm×分群桶上的计数发生变化，
该预估立即作废，并按原观测截点、同一对文案创建重算预估（排队水位取新事务时刻，
因此重算结果包含本次补报及此前全部已收妥事件）。

已审核（approved/declined）或已作废的预估不在处理范围内：先获批的换版及其
当时的概率与依据保持可追溯。
"""

from core.jobs import enqueue

from . import attribution

COUNT_FIELDS = ("impressions", "clicks", "mature_clicks", "conversions")
ARMS = ("baseline", "candidate")
SEGMENTS = ("guest", "member")

VOID_REASON_TEMPLATE = (
    "迟到补报 {table} 事件 {event_key} 改变分群计数（{changed}），"
    "原预估作废，按原截点与同一对文案重算"
)


def _count_index(rows):
    return {
        (row["arm"], row["segment"]): {field: int(row[field]) for field in COUNT_FIELDS}
        for row in rows
    }


def _diff_buckets(pinned, live):
    """返回计数发生变化的 arm/分群及字段，空列表表示补报不影响任何计数。"""
    changed = []
    zero = {field: 0 for field in COUNT_FIELDS}
    for arm in ARMS:
        for segment in SEGMENTS:
            key = (arm, segment)
            before = pinned.get(key, zero)
            after = live.get(key, zero)
            fields = [field for field in COUNT_FIELDS if before[field] != after[field]]
            if fields:
                changed.append(f"{arm}/{segment}:{','.join(fields)}")
    return changed


def root_placement(conn, table, event_row):
    """把任意一类事件回溯到归因所用曝光的导读位（及创意）。"""
    key = event_row["event_key"]
    if table == "newsletter_exposures":
        return event_row["placement_code"], int(event_row["creative_id"])
    if table == "newsletter_clicks":
        row = conn.execute("""
            SELECT e.placement_code AS placement_code, e.creative_id AS creative_id
            FROM newsletter_clicks c
            JOIN newsletter_exposures e ON e.event_key = c.exposure_key
            WHERE c.event_key = %s
        """, (key,)).fetchone()
    else:
        row = conn.execute("""
            SELECT e.placement_code AS placement_code, e.creative_id AS creative_id
            FROM newsletter_subscriptions s
            JOIN newsletter_clicks c ON c.event_key = s.click_key
            JOIN newsletter_exposures e ON e.event_key = c.exposure_key
            WHERE s.event_key = %s
        """, (key,)).fetchone()
    if row is None:
        return None
    return row["placement_code"], int(row["creative_id"])


def create_replacement(conn, old_forecast, reason):
    """按原截点和同一对文案创建重算预估并入队。"""
    replacement = conn.execute("""
        INSERT INTO editorial_forecasts
            (placement_code, baseline_id, candidate_id, observation_cutoff, status, supersedes_id)
        VALUES (%s, %s, %s, %s, 'queued', %s)
        RETURNING *
    """, (
        old_forecast["placement_code"],
        old_forecast["baseline_id"],
        old_forecast["candidate_id"],
        old_forecast["observation_cutoff"],
        old_forecast["id"],
    )).fetchone()
    job = enqueue(conn, "newsletter_forecast", {"forecast_id": replacement["id"]})
    conn.execute(
        "UPDATE editorial_forecasts SET worker_job_id = %s WHERE id = %s",
        (job["id"], replacement["id"]),
    )
    return replacement


def handle_new_event(conn, table, event_row):
    """新事件收妥后的补报处理；与事件入库处于同一事务，保证“先收妥即生效”。"""
    root = root_placement(conn, table, event_row)
    if root is None:
        return []
    placement_code, _creative_id = root

    # 锁定该导读位全部未审核预估，串行化并发的补报判定与状态流转。
    forecasts = conn.execute("""
        SELECT * FROM editorial_forecasts
        WHERE placement_code = %s AND status IN ('queued', 'estimated')
        ORDER BY id FOR UPDATE
    """, (placement_code,)).fetchall()

    actions = []
    for forecast in forecasts:
        # pinned：该预估排队水位下的计数（旧结果口径）；live：含本次补报的当前计数。
        pinned = _count_index(attribution.mature_counts(conn, forecast))
        live = _count_index(attribution.live_counts(conn, forecast))
        changed = _diff_buckets(pinned, live)
        if not changed:
            # 例如窗外订阅：事件照收，但不改变任何分群计数，预估继续有效、审核照常。
            continue

        reason = VOID_REASON_TEMPLATE.format(
            table=table, event_key=event_row["event_key"], changed="、".join(changed)
        )
        replacement = create_replacement(conn, forecast, reason)
        conn.execute("""
            UPDATE editorial_forecasts
            SET status = 'voided', voided_at = now(), void_reason = %s, replaced_by_id = %s
            WHERE id = %s
        """, (reason, replacement["id"], forecast["id"]))
        actions.append({
            "voided_forecast_id": forecast["id"],
            "replacement_forecast_id": replacement["id"],
            "changed_buckets": changed,
        })
    return actions
