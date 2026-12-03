def _count_statement(*, pinned: bool) -> str:
    # 同一条聚合语句保证四个分群读取一致快照。
    # pinned=True 时只统计预估排队时刻（f.queued_at）之前已收妥的事件，
    # 即“排队时定下这次用哪些已收到的事件”；pinned=False 读取当前全部事件，
    # 供补报影响判定比较计数是否改变。
    exposure_receipt = "AND e.received_at <= f.queued_at" if pinned else ""
    click_receipt = "AND c.received_at <= f.queued_at" if pinned else ""
    subscription_receipt = "AND s.received_at <= f.queued_at" if pinned else ""
    return f"""
        WITH windows AS (
            SELECT
                CASE WHEN e.creative_id = f.baseline_id THEN 'baseline' ELSE 'candidate' END AS arm,
                e.segment,
                c.happened_at,
                c.happened_at + make_interval(hours => p.conversion_hours) AS conversion_deadline,
                s.happened_at AS converted_at,
                f.observation_cutoff
            FROM editorial_forecasts f
            JOIN editorial_placements p ON p.code = f.placement_code
            JOIN newsletter_exposures e
              ON e.placement_code = p.code AND e.creative_id IN (f.baseline_id, f.candidate_id)
            LEFT JOIN newsletter_clicks c
              ON c.exposure_key = e.event_key
                AND c.happened_at <= e.happened_at + make_interval(hours => p.click_hours)
                {click_receipt}
            LEFT JOIN newsletter_subscriptions s ON s.click_key = c.event_key
                {subscription_receipt}
            WHERE f.id = %s AND e.happened_at + make_interval(hours => p.click_hours) <= f.observation_cutoff
                {exposure_receipt}
        )
        SELECT arm, segment, count(*) AS impressions, count(happened_at) AS clicks,
            count(*) FILTER (WHERE conversion_deadline <= observation_cutoff) AS mature_clicks,
            count(*) FILTER (
              WHERE conversion_deadline <= observation_cutoff AND converted_at <= conversion_deadline
            ) AS conversions
        FROM windows GROUP BY arm, segment
    """


def mature_counts(conn, forecast):
    # 预估计算口径：排队水位之前已收到的事件。
    return conn.execute(_count_statement(pinned=True), (forecast["id"],)).fetchall()


def live_counts(conn, forecast):
    # 补报影响判定口径：当前事务可见的全部事件（含刚收妥的补报）。
    return conn.execute(_count_statement(pinned=False), (forecast["id"],)).fetchall()
