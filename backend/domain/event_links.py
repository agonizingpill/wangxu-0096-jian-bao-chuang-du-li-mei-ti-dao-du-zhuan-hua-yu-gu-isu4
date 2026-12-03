from psycopg import sql

from core.errors import DomainError


def insert_event(conn, table, payload):
    fields = tuple(payload)
    statement = sql.SQL("""
        INSERT INTO {} ({}) VALUES ({}) ON CONFLICT (event_key) DO NOTHING RETURNING *
    """).format(sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, fields)),
                sql.SQL(", ").join(sql.Placeholder(field) for field in fields))
    new = conn.execute(statement, payload).fetchone()
    if new is not None:
        # 新收妥的事件才可能是改变计数的补报；重放（同键同内容）不触发作废。
        from domain.supplements import handle_new_event

        handle_new_event(conn, table, new)
        return {key: new[key] for key in fields}
    existing = conn.execute(
        sql.SQL("SELECT * FROM {} WHERE event_key = %s").format(sql.Identifier(table)),
        (payload["event_key"],),
    ).fetchone()
    if existing is None or any(existing[key] != value for key, value in payload.items()):
        raise DomainError(409, "事件编号已被另一条内容使用")
    return {key: existing[key] for key in fields}


def load_parent(conn, table, key, missing):
    row = conn.execute(
        sql.SQL("SELECT * FROM {} WHERE event_key = %s FOR SHARE").format(sql.Identifier(table)),
        (key,),
    ).fetchone()
    if row is None:
        raise DomainError(409, missing)
    return row
