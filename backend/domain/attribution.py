def mature_counts(conn, forecast):
    # Keep the joins in one statement so all segments use the same database read snapshot.
    return conn.execute("""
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
            LEFT JOIN newsletter_subscriptions s ON s.click_key = c.event_key
            WHERE f.id = %s AND e.happened_at + make_interval(hours => p.click_hours) <= f.observation_cutoff
        )
        SELECT arm, segment, count(*) AS impressions, count(happened_at) AS clicks,
            count(*) FILTER (WHERE conversion_deadline <= observation_cutoff) AS mature_clicks,
            count(*) FILTER (
              WHERE conversion_deadline <= observation_cutoff AND converted_at <= conversion_deadline
            ) AS conversions
        FROM windows GROUP BY arm, segment
    """, (forecast["id"],)).fetchall()
