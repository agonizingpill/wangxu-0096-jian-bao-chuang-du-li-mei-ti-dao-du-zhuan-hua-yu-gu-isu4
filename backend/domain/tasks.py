from core.errors import DomainError

from .forecasts import calculate


def run(conn, kind, payload):
    if kind != "newsletter_forecast":
        raise DomainError(422, "无法识别独立媒体预估任务")
    return calculate(conn, payload["forecast_id"])
