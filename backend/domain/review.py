from core.errors import DomainError

from .catalog import featured_creative, get_placement
from .forecasts import estimates, get_forecast
from .posterior import approval_blockers


def decide(conn, row_id, change, reviewer):
    row = get_forecast(conn, row_id, lock=True)
    if row["status"] != "estimated":
        raise DomainError(409, "仅能审核已出值且尚未审核的预估")
    policy = get_placement(conn, row["placement_code"], lock=True)
    if change.decision == "approve":
        featured = featured_creative(conn, policy["code"])
        if featured is None or featured["id"] != row["baseline_id"]:
            raise DomainError(409, "现用文案已更换，需以现用版本重新预估")
        blockers = approval_blockers(estimates(conn, row_id), policy)
        if blockers:
            raise DomainError(409, "暂不能转正：" + "；".join(blockers))
        conn.execute("UPDATE editorial_creatives SET state = 'test' WHERE id = %s", (row["baseline_id"],))
        conn.execute("UPDATE editorial_creatives SET state = 'featured' WHERE id = %s", (row["candidate_id"],))
    status = "approved" if change.decision == "approve" else "declined"
    return conn.execute("""
        UPDATE editorial_forecasts SET status = %s, review_note = %s, reviewed_by = %s, reviewed_at = now()
        WHERE id = %s RETURNING *
    """, (status, change.note, reviewer, row_id)).fetchone()
