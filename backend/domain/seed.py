from datetime import datetime, timedelta, timezone


def seed(conn):
    conn.execute("""
        INSERT INTO editorial_placements
            (code, name, click_hours, conversion_hours, min_impressions, min_clicks)
        VALUES ('lead-window', '折岸通讯晨刊导读首位', 2, 24, 3, 2)
        ON CONFLICT (code) DO NOTHING
    """)
    # The first two creatives are installed once and their review state survives reseeding.
    for slug, headline, state in (
        ("week-summary", "这一周的海边见闻", "featured"),
        ("guide-opening", "赶早班前读完的四个现场", "test"),
    ):
        if conn.execute("""
            SELECT 1 FROM editorial_creatives WHERE placement_code = 'lead-window' AND slug = %s
        """, (slug,)).fetchone() is None:
            conn.execute("""
                INSERT INTO editorial_creatives (placement_code, slug, headline, state)
                VALUES ('lead-window', %s, %s, %s) ON CONFLICT DO NOTHING
            """, (slug, headline, state))
    noon = datetime(2026, 11, 28, 8, tzinfo=timezone.utc)

    for slug, click_count, conversions in (("week-summary", 2, 1), ("guide-opening", 3, 2)):
        creative = conn.execute("""
            SELECT id FROM editorial_creatives WHERE placement_code = 'lead-window' AND slug = %s
        """, (slug,)).fetchone()["id"]
        for segment in ("guest", "member"):
            for n in range(4):
                key = f"{slug}-{segment}-{n}"
                conn.execute("""
                    INSERT INTO newsletter_exposures
                        (event_key, placement_code, creative_id, segment, reader_key, happened_at)
                    VALUES (%s, 'lead-window', %s, %s, %s, %s) ON CONFLICT DO NOTHING
                """, (key, creative, segment, "reader-" + key, noon))
                if n < click_count:
                    clicked = noon + timedelta(minutes=10 + n)
                    conn.execute("""
                        INSERT INTO newsletter_clicks (event_key, exposure_key, happened_at)
                        VALUES (%s, %s, %s) ON CONFLICT DO NOTHING
                    """, ("c-" + key, key, clicked))
                    if n < conversions or slug == "guide-opening":
                        elapsed_hours = 3 if n < conversions else 29
                        conn.execute("""
                            INSERT INTO newsletter_subscriptions (event_key, click_key, happened_at)
                            VALUES (%s, %s, %s) ON CONFLICT DO NOTHING
                        """, ("s-" + key, "c-" + key, clicked + timedelta(hours=elapsed_hours)))
