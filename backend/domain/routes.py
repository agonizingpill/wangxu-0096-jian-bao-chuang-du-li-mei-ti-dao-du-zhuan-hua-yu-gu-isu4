from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction

from . import catalog, engagement, exposures, forecasts, review
from .contracts import Click, Creative, CreativeInput, Detail, Exposure, Forecast, ForecastRequest, Placement, Review, Subscription

router = APIRouter(prefix="/brief", tags=["Newsletter"])
editor = allow("operator", "admin")
lead = allow("admin")
reader = allow()


@router.get("/placements", response_model=list[Placement])
def placements(_principal=Depends(reader)):
    with transaction() as conn:
        return catalog.placements(conn)


@router.post("/placements", status_code=201, response_model=Placement)
def register_placement(change: Placement, _principal=Depends(lead)):
    with transaction() as conn:
        return catalog.register_placement(conn, change)


@router.get("/placements/{code}/creatives", response_model=list[Creative])
def creatives(code: str, _principal=Depends(reader)):
    with transaction() as conn:
        return catalog.creatives(conn, code)


@router.post("/placements/{code}/creatives", status_code=201, response_model=Creative)
def register_creative(code: str, change: CreativeInput, _principal=Depends(editor)):
    with transaction() as conn:
        return catalog.register_creative(conn, code, change)


@router.get("/placements/{code}/event-totals")
def event_totals(code: str, _principal=Depends(reader)):
    with transaction() as conn:
        return exposures.timeline(conn, code)


@router.post("/events/exposures", status_code=201, response_model=Exposure)
def exposure(event: Exposure, _principal=Depends(editor)):
    with transaction() as conn:
        return exposures.record(conn, event)


@router.post("/events/clicks", status_code=201, response_model=Click)
def click(event: Click, _principal=Depends(editor)):
    with transaction() as conn:
        return engagement.click(conn, event)


@router.post("/events/subscriptions", status_code=201, response_model=Subscription)
def subscription(event: Subscription, _principal=Depends(editor)):
    with transaction() as conn:
        return engagement.subscribe(conn, event)


@router.get("/placements/{code}/forecasts", response_model=list[Forecast])
def forecasts_for(code: str, _principal=Depends(reader)):
    with transaction() as conn:
        return forecasts.forecasts(conn, code)


@router.post("/placements/{code}/forecasts", status_code=202)
def queue_forecast(code: str, change: ForecastRequest, _principal=Depends(editor)):
    with transaction() as conn:
        return forecasts.queue(conn, code, change)


@router.get("/forecasts/{row_id}", response_model=Detail)
def results(row_id: int, _principal=Depends(reader)):
    with transaction() as conn:
        return forecasts.detail(conn, row_id)


@router.post("/forecasts/{row_id}/review", response_model=Forecast)
def approve_or_decline(row_id: int, change: Review, principal=Depends(lead)):
    with transaction() as conn:
        return review.decide(conn, row_id, change, principal["id"])
