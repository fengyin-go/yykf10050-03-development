"""版本对照复核接口：版本对照视图、差异定位单、分段指派与迟到附件核对。

业务规则全部在 ``app.services.version_review`` / ``app.scenario`` 中，
路由层只做参数接收与结果回传；业务失败沿用平台约定返回 200 + ``ok:false``。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.scenario import check_sheet
from app.services.version_review import version_review_service

router = APIRouter(prefix="/api/version-review", tags=["版本对照复核"])


class WorkflowPayload(BaseModel):
    opinion: str | None = None
    conclusion: str | None = None
    target_segment_id: str | None = None
    segment_id: str | None = None
    sheet_id: str | None = None
    compare_id: int | None = None
    compare_no: str | None = None
    assignee: str | None = None
    title: str | None = None
    summary: str | None = None
    allow_attachment: bool = False
    force: bool = False
    values: dict[str, Any] = Field(default_factory=dict)


@router.get("/state")
def get_state() -> dict[str, Any]:
    """完整场景状态（含版本对照分组与每张定位单的实时核对结果）。"""
    return version_review_service.state_snapshot()


@router.get("/mapping")
def get_mapping() -> dict[str, Any]:
    """新增的版本对照视图：以旧句为锚点展示正文/附件对应依据与各自等级。"""
    return version_review_service.mapping_view()


@router.post("/reset")
def reset_scenario() -> dict[str, Any]:
    return version_review_service.reset_scenario()


@router.post("/sheets")
def create_sheet(payload: WorkflowPayload) -> dict[str, Any]:
    body = payload.model_dump(exclude_none=True)
    return version_review_service.create_sheet(body)


@router.get("/sheets/{sheet_id}")
def get_sheet(sheet_id: str) -> dict[str, Any]:
    sheet = version_review_service.get_sheet(sheet_id)
    if sheet is None:
        return {"ok": False, "message": f"差异定位单 {sheet_id} 不存在"}
    return {"ok": True, "sheet": sheet,
            "issues": check_sheet(version_review_service._bundle(), sheet)}


@router.post("/sheets/{sheet_id}/opinion")
def save_opinion(sheet_id: str, payload: WorkflowPayload) -> dict[str, Any]:
    return version_review_service.save_opinion(sheet_id, payload.opinion)


@router.post("/sheets/{sheet_id}/submit")
def submit_signature(sheet_id: str) -> dict[str, Any]:
    return version_review_service.submit_signature(sheet_id)


@router.post("/sheets/{sheet_id}/check")
def check_sheet(sheet_id: str) -> dict[str, Any]:
    return version_review_service.check_sheet(sheet_id)


@router.post("/sheets/{sheet_id}/sign")
def sign_sheet(sheet_id: str, payload: WorkflowPayload) -> dict[str, Any]:
    return version_review_service.sign_sheet(sheet_id, payload.model_dump(exclude_none=True))


@router.post("/sheets/{sheet_id}/reopen")
def reopen_sheet(sheet_id: str, payload: WorkflowPayload) -> dict[str, Any]:
    return version_review_service.reopen_sheet(sheet_id, payload.model_dump(exclude_none=True))


@router.post("/segments/{segment_id}/assign")
def assign_segment(segment_id: str, payload: WorkflowPayload) -> dict[str, Any]:
    return version_review_service.assign_segment(segment_id, payload.model_dump(exclude_none=True))


@router.post("/segments/{segment_id}/restore-original")
def restore_original(segment_id: str) -> dict[str, Any]:
    return version_review_service.restore_original(segment_id)


@router.post("/attachments/late-arrive")
def late_attachment_arrive(payload: WorkflowPayload) -> dict[str, Any]:
    return version_review_service.arrive_late_attachment(payload.model_dump(exclude_none=True))


@router.post("/versions/add-c")
def add_version_c(payload: WorkflowPayload) -> dict[str, Any]:
    return version_review_service.add_version_c(payload.model_dump(exclude_none=True))


@router.get("/reviews/{review_id}/lookback")
def review_lookback(review_id: str) -> dict[str, Any]:
    lookback = version_review_service.lookback(review_id)
    if lookback is None:
        return {"ok": False, "message": f"复核记录 {review_id} 不存在"}
    return {"ok": True, "lookback": lookback}
