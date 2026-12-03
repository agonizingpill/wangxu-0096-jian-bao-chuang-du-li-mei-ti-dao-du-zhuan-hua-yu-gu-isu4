from datetime import datetime, timezone

from core.errors import DomainError
from core.jobs import enqueue

from .attribution import mature_counts
from .catalog import featured_creative, get_creative, get_placement
from .posterior import approval_blockers, expected, smooth


def forecasts(conn, code):
    get_placement(conn, code)
    return conn.execute("""
        SELECT * FROM editorial_forecasts WHERE placement_code = %s ORDER BY id DESC LIMIT 100
    """, (code,)).fetchall()


def get_forecast(conn, row_id, *, lock=False):
    statement = "SELECT * FROM editorial_forecasts WHERE id = %s"
    if lock:
        statement += " FOR UPDATE"
    row = conn.execute(statement, (row_id,)).fetchone()
    if row is None:
        raise DomainError(404, "预估不存在")
    return row


def estimates(conn, row_id):
    return conn.execute("""
        SELECT arm, segment, impressions, clicks, mature_clicks, conversions, ctr, cvr
        FROM forecast_segments WHERE forecast_id = %s ORDER BY arm, segment
    """, (row_id,)).fetchall()


def detail(conn, row_id):
    row = get_forecast(conn, row_id)
    details = estimates(conn, row_id)
    policy = get_placement(conn, row["placement_code"])
    return {
        **row, "estimates": details, "expected_signups_per_impression": expected(details),
        "approval_blockers": approval_blockers(details, policy),
    }


def queue(conn, code, change):
    get_placement(conn, code, lock=True)
    candidate = get_creative(conn, code, change.candidate_id)
    feature = featured_creative(conn, code)
    if feature is None or candidate["state"] != "test":
        raise DomainError(409, "预估需使用已排定的现用文案和另一条测试文案")
    if change.observation_cutoff > datetime.now(timezone.utc):
        raise DomainError(422, "观测截点不可位于未来")
    row = conn.execute("""
        INSERT INTO editorial_forecasts (placement_code, baseline_id, candidate_id, observation_cutoff)
        VALUES (%s, %s, %s, %s) RETURNING id
    """, (code, feature["id"], candidate["id"], change.observation_cutoff)).fetchone()
    job = enqueue(conn, "newsletter_forecast", {"forecast_id": row["id"]})
    conn.execute("UPDATE editorial_forecasts SET worker_job_id = %s WHERE id = %s", (job["id"], row["id"]))
    return {"forecast_id": row["id"], "job": job}


def calculate(conn, row_id):
    row = get_forecast(conn, row_id, lock=True)
    if row["status"] == "voided":
        # 排队后、执行前被有效补报作废：旧任务无需再算，重算由接替预估的新任务完成。
        return {"forecast_id": row_id, "status": "voided", "replaced_by_id": row["replaced_by_id"]}
    if row["status"] != "queued":
        raise DomainError(409, "预估已执行")
    results = smooth(mature_counts(conn, row))
    with conn.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO forecast_segments (forecast_id, arm, segment, impressions, clicks,
                mature_clicks, conversions, ctr, cvr) VALUES (%(forecast_id)s, %(arm)s, %(segment)s,
                %(impressions)s, %(clicks)s, %(mature_clicks)s, %(conversions)s, %(ctr)s, %(cvr)s)
        """, [{**item, "forecast_id": row_id} for item in results])
    conn.execute("UPDATE editorial_forecasts SET status = 'estimated' WHERE id = %s", (row_id,))
    return {
        "forecast_id": row_id, "mature_clicks": sum(item["mature_clicks"] for item in results),
        "expected_signups_per_impression": expected(results),
    }
