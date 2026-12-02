from core.errors import DomainError

from .event_links import insert_event, load_parent


def click(conn, event):
    exposure = load_parent(conn, "newsletter_exposures", event.exposure_key, "点击缺少对应的曝光事件")
    if event.happened_at < exposure["happened_at"]:
        raise DomainError(409, "点击时间早于曝光")
    return insert_event(conn, "newsletter_clicks", event.model_dump())


def subscribe(conn, event):
    parent = load_parent(conn, "newsletter_clicks", event.click_key, "订阅缺少对应的点击事件")
    if event.happened_at < parent["happened_at"]:
        raise DomainError(409, "订阅时间早于点击")
    return insert_event(conn, "newsletter_subscriptions", event.model_dump())
