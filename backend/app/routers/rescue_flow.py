"""救护再收治、返站交接与放归复核接口。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services import rescue_flow

router = APIRouter(prefix="/api/rescue-flow", tags=["救护再收治"])


class ReadmitPayload(BaseModel):
    rescue_record_id: int
    release_id: int
    symptoms: str
    doctor: str


class PickupPayload(BaseModel):
    group: str
    request_id: str


class TransferPayload(BaseModel):
    from_group: str
    to_group: str
    note: str = ""
    request_id: str


class ReturnTripPayload(BaseModel):
    group: str
    itinerary: str
    request_id: str = ""


class ArrivalPayload(BaseModel):
    group: str
    credential: str = ""
    request_id: str = ""


class AdmitPayload(BaseModel):
    receiver: str
    credential: str
    request_id: str = ""


class RecheckPayload(BaseModel):
    sample_code: str
    reviewer: str
    result: str
    note: str = ""


class ReleasePayload(BaseModel):
    rescue_record_id: int
    recheck_id: int
    destination: str
    original_group: str = ""
    handover_point: str = ""
    applicant: str = ""


def _result(ok: bool, message: str, data: dict[str, Any] | None) -> dict[str, Any]:
    return {"ok": ok, "message": message, "data": data}


@router.get("/lists")
def flow_lists() -> dict[str, Any]:
    return rescue_flow.lists()


@router.get("/animal/{animal}")
def animal_trace(animal: str) -> dict[str, Any]:
    return rescue_flow.animal_trace(animal)


@router.get("/releases/{release_id}")
def release_detail(release_id: int) -> dict[str, Any]:
    detail = rescue_flow.release_detail(release_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"放归处置 {release_id} 不存在")
    return detail


@router.get("/handovers/{handover_id}")
def handover_detail(handover_id: int) -> dict[str, Any]:
    detail = rescue_flow.handover_detail(handover_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"运输交接 {handover_id} 不存在")
    return detail


@router.post("/readmits")
def submit_readmit(payload: ReadmitPayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.submit_readmit(
        rescue_record_id=payload.rescue_record_id,
        release_id=payload.release_id,
        symptoms=payload.symptoms,
        doctor=payload.doctor,
    )
    return _result(ok, message, data)


@router.post("/handovers/{handover_id}/pickup")
def confirm_pickup(handover_id: int, payload: PickupPayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.confirm_pickup(
        handover_id, group=payload.group, request_id=payload.request_id)
    return _result(ok, message, data)


@router.post("/handovers/{handover_id}/release-delivery")
def confirm_release_delivery(handover_id: int, payload: PickupPayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.confirm_release_delivery(
        handover_id, group=payload.group)
    return _result(ok, message, data)


@router.post("/handovers/{handover_id}/transfer")
def transfer_custody(handover_id: int, payload: TransferPayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.transfer_custody(
        handover_id,
        from_group=payload.from_group,
        to_group=payload.to_group,
        note=payload.note,
        request_id=payload.request_id,
    )
    return _result(ok, message, data)


@router.post("/handovers/{handover_id}/return-trip")
def confirm_return_trip(handover_id: int, payload: ReturnTripPayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.confirm_return_trip(
        handover_id, group=payload.group, itinerary=payload.itinerary,
        request_id=payload.request_id)
    return _result(ok, message, data)


@router.post("/handovers/{handover_id}/arrival")
def register_arrival(handover_id: int, payload: ArrivalPayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.register_arrival(
        handover_id, group=payload.group, credential=payload.credential,
        request_id=payload.request_id)
    return _result(ok, message, data)


@router.post("/handovers/{handover_id}/admit")
def confirm_admission(handover_id: int, payload: AdmitPayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.confirm_admission(
        handover_id, receiver=payload.receiver, credential=payload.credential,
        request_id=payload.request_id)
    return _result(ok, message, data)


@router.get("/recheck/context")
def recheck_context(sample: str = Query(description="遗传样本编号")) -> dict[str, Any]:
    ok, message, data = rescue_flow.recheck_context(sample)
    return _result(ok, message, data)


@router.post("/rechecks")
def register_recheck(payload: RecheckPayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.register_recheck(
        sample_code=payload.sample_code, reviewer=payload.reviewer,
        result=payload.result, note=payload.note)
    return _result(ok, message, data)


@router.post("/releases")
def apply_release(payload: ReleasePayload) -> dict[str, Any]:
    ok, message, data = rescue_flow.apply_release(
        rescue_record_id=payload.rescue_record_id,
        recheck_id=payload.recheck_id,
        destination=payload.destination,
        original_group=payload.original_group,
        handover_point=payload.handover_point,
        applicant=payload.applicant,
    )
    return _result(ok, message, data)
