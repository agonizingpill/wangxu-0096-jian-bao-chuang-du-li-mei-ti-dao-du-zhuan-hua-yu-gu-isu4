from core.errors import DomainError


def placements(conn):
    return conn.execute("SELECT * FROM editorial_placements ORDER BY code").fetchall()


def get_placement(conn, code, *, lock=False):
    sql = "SELECT * FROM editorial_placements WHERE code = %s"
    if lock:
        sql += " FOR UPDATE"
    row = conn.execute(sql, (code,)).fetchone()
    if row is None:
        raise DomainError(404, "导读位不存在")
    return row


def register_placement(conn, data):
    return conn.execute("""
        INSERT INTO editorial_placements
            (code, name, click_hours, conversion_hours, min_impressions, min_clicks)
        VALUES (%(code)s, %(name)s, %(click_hours)s, %(conversion_hours)s, %(min_impressions)s, %(min_clicks)s)
        RETURNING *
    """, data.model_dump()).fetchone()


def register_creative(conn, code, creative):
    get_placement(conn, code, lock=True)
    featured = featured_creative(conn, code)
    state = "test" if featured else "featured"
    return conn.execute("""
        INSERT INTO editorial_creatives (placement_code, slug, headline, state)
        VALUES (%s, %s, %s, %s) RETURNING *
    """, (code, creative.slug, creative.headline, state)).fetchone()


def featured_creative(conn, code):
    return conn.execute("""
        SELECT * FROM editorial_creatives WHERE placement_code = %s AND state = 'featured'
    """, (code,)).fetchone()


def get_creative(conn, code, creative_id):
    row = conn.execute("""
        SELECT * FROM editorial_creatives WHERE placement_code = %s AND id = %s
    """, (code, creative_id)).fetchone()
    if row is None:
        raise DomainError(404, "素材不属于该导读位")
    return row


def creatives(conn, code):
    get_placement(conn, code)
    return conn.execute("""
        SELECT * FROM editorial_creatives WHERE placement_code = %s ORDER BY id
    """, (code,)).fetchall()
