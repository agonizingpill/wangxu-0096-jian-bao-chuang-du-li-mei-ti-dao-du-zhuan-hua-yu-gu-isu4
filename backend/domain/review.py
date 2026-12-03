from core.db import placement_advisory_lock
from core.errors import DomainError

from .catalog import featured_creative, get_placement
from .forecasts import estimates, get_forecast
from .posterior import approval_blockers


def decide(conn, row_id, change, reviewer):
    # 先普通读取导读位，再取得与补报入库相同的位级咨询锁，避免并发换版时的锁交叉。
    located = get_forecast(conn, row_id)
    placement_advisory_lock(conn, located["placement_code"])

    row = get_forecast(conn, row_id, lock=True)
    if row["status"] == "voided":
        raise DomainError(
            409,
            "该预估已被先收妥且改变分群计数的迟到补报作废，请审核按原截点重算的新预估",
        )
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
