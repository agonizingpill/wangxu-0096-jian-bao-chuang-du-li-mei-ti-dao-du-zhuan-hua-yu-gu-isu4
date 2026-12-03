from core.db import placement_advisory_lock

from .catalog import get_creative, get_placement
from .event_links import insert_event


def record(conn, event):
    get_creative(conn, event.placement_code, event.creative_id)
    # 与审核换版共用同一把导读位事务咨询锁，保证补报作废与批准不交叉。
    placement_advisory_lock(conn, event.placement_code)
    return insert_event(conn, "newsletter_exposures", event.model_dump())


def timeline(conn, code):
    get_placement(conn, code)
    return conn.execute("""
        SELECT e.creative_id, e.segment, count(*) AS exposures,
               count(c.event_key) AS clicks, count(s.event_key) AS subscriptions
        FROM newsletter_exposures e
        LEFT JOIN newsletter_clicks c ON c.exposure_key = e.event_key
        LEFT JOIN newsletter_subscriptions s ON s.click_key = c.event_key
        WHERE e.placement_code = %s
        GROUP BY e.creative_id, e.segment ORDER BY e.creative_id, e.segment
    """, (code,)).fetchall()
