"""版本对照复核领域服务：版本对照视图、差异定位单、分段指派与签字核对。

状态全部保存在 store 的 ``version_review_state`` 模块键下（单个场景 bundle），
并把人工复核记录镜像到通用 ``review`` 模块，便于从人工复核列表回查。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.scenario import (
    BODY_TARGET_ID,
    C_VERSION_TEXT,
    CONFIRM_CONCLUSION,
    SEED_REVIEW_ID,
    SEED_SHEET_ID,
    build_initial_state,
    check_sheet,
    mapping_groups,
    mapping_fingerprint,
    segment_by_id,
)
from app.store import store

STATE_KEY = "version_review_state"
REVIEW_MODULE = "review"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class VersionReviewService:
    """版本对照 + 差异定位单 + 分段复核的用例编排。"""

    # ------------------------------------------------------------------ 读取
    def _bundle(self) -> dict[str, Any]:
        rows = store.rows(STATE_KEY)
        if rows:
            return rows[0]
        # 正常情况下 seed.py 已写入初始 bundle；兜底再初始化一次。
        bundle = build_initial_state()
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            records.append(bundle)
        return bundle

    def state_snapshot(self) -> dict[str, Any]:
        state = self._bundle()
        return {
            **state,
            "fingerprint": mapping_fingerprint(state),
            "groups": mapping_groups(state),
            "checks": {
                sheet["sheet_id"]: check_sheet(state, sheet)
                for sheet in state["sheets"]
            },
        }

    def mapping_view(self) -> dict[str, Any]:
        state = self._bundle()
        return {
            "contract": state["contract"],
            "map_revision": state["map_revision"],
            "fingerprint": mapping_fingerprint(state),
            "versions": state["versions"],
            "groups": mapping_groups(state),
        }

    def get_sheet(self, sheet_id: str) -> dict[str, Any] | None:
        return next((s for s in self._bundle()["sheets"] if s["sheet_id"] == sheet_id), None)

    def lookback(self, review_id: str) -> dict[str, Any] | None:
        review = next(
            (r for r in self._bundle()["reviews"] if r["review_id"] == review_id),
            None,
        )
        if review is None:
            return None
        return {
            "review_id": review["review_id"],
            "sheet_id": review["sheet_id"],
            "status": review["status"],
            "opinion": review["opinion"],
            "conclusion": review["conclusion"],
            "confirmed_at": review.get("confirmed_at"),
            # 确认时冻结的乙版正文原文与旧等级；后续新增丙版不影响该快照。
            "snapshot": review.get("snapshot"),
            "immutable": True,
        }

    # ------------------------------------------------------------------ 工具
    def _event(self, state: dict[str, Any], kind: str, title: str, detail: str) -> None:
        state.setdefault("events", []).append(
            {"at": _now(), "kind": kind, "title": title, "detail": detail}
        )

    def _sheet_event(self, sheet: dict[str, Any], action: str, detail: str) -> None:
        sheet.setdefault("history", []).append({"at": _now(), "action": action, "detail": detail})
        sheet["updated_at"] = _now()

    def _mirror_review(self, review: dict[str, Any]) -> None:
        """把场景复核记录同步到通用 review 模块（幂等 upsert）。"""
        confirmed = review["status"] == "已确认"
        segment = segment_by_id(self._bundle(), review.get("segment_id")) or {}
        original_result = (
            f"{review.get('version_label', '乙版')}{review.get('channel', '正文')}"
            f"《{segment.get('title', review.get('segment_id', ''))}》"
            f"风险等级 {segment.get('risk_level', review.get('risk_level', '待评定'))}"
        )
        workflow = {
            "review_id": review["review_id"],
            "sheet_id": review.get("sheet_id"),
            "segment_id": review.get("segment_id"),
            "channel": review.get("channel"),
            "version_label": review.get("version_label"),
            "risk_level": segment.get("risk_level"),
            "scenario_key": "compensation-split",
        }
        with store.edit(REVIEW_MODULE):
            rows = store.rows(REVIEW_MODULE)
            target = next((r for r in rows if r.get("复核编号") == review["review_id"]), None)
            if target is None:
                target = {"id": max((int(r.get("id", 0)) for r in rows), default=0) + 1}
                rows.append(target)
            target.update(
                {
                    "status": "已确认" if confirmed else "待确认",
                    "pending": not confirmed,
                    "abnormal": False,
                    "复核编号": review["review_id"],
                    "原评估结果": original_result,
                    "复核意见": review.get("opinion", ""),
                    "最终结论": review.get("conclusion", ""),
                    "负责人": review.get("assignee") or state_reviewer(review),
                    "附注": (
                        f"版本对照复核：差异定位单 {review.get('sheet_id')}；"
                        f"结论适用 {review.get('version_label', '乙版')}"
                        f"{review.get('channel', '正文')}段 {review.get('segment_id')}。"
                    ),
                    "workflow": workflow,
                }
            )

    # ------------------------------------------------------------------ 动作
    def save_opinion(self, sheet_id: str, opinion: str | None) -> dict[str, Any]:
        if opinion is None or not str(opinion).strip():
            return {"ok": False, "message": "复核意见不能为空"}
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            sheet = next((s for s in state["sheets"] if s["sheet_id"] == sheet_id), None)
            if sheet is None:
                return {"ok": False, "message": f"差异定位单 {sheet_id} 不存在"}
            if sheet["status"] == "已签字":
                return {"ok": False, "message": "差异定位单已签字确认，意见不可再修改"}
            sheet["opinion"] = str(opinion).strip()
            review = next((r for r in state["reviews"] if r["review_id"] == sheet["review_id"]), None)
            if review is not None:
                review["opinion"] = sheet["opinion"]
            self._sheet_event(sheet, "保存复核意见", "原意见已保存，仍绑定所选正文段 "
                                  f"{sheet['target_segment_id']}（{sheet['target_channel']}）。")
            return {"ok": True, "message": "复核意见已保存到所选正文段", "sheet": dict(sheet)}

    def submit_signature(self, sheet_id: str) -> dict[str, Any]:
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            sheet = next((s for s in state["sheets"] if s["sheet_id"] == sheet_id), None)
            if sheet is None:
                return {"ok": False, "message": f"差异定位单 {sheet_id} 不存在"}
            if sheet["status"] == "已签字":
                return {"ok": False, "message": "该差异定位单已签字，无需重复发起"}
            if not sheet.get("opinion"):
                return {"ok": False, "message": "请先填写复核意见再发起签字请求"}
            sheet["status"] = "待签字"
            sheet["signature_request"] = {
                "request_id": f"SIGN-{datetime.now().strftime('%H%M%S')}",
                "status": "在途",
                "channel": "电子签字请求",
                "created_at": _now(),
                "note": "签字请求已发出，等待签字确认。",
            }
            self._sheet_event(sheet, "发起签字请求", "签字请求在途；冻结当前映射版本 "
                                  f"r{sheet['frozen_map_revision']}。")
            self._event(state, "signature", "签字请求在途",
                        f"差异定位单 {sheet_id} 的签字请求已发出。")
            return {"ok": True, "message": "签字请求已发起，当前状态为在途", "sheet": dict(sheet)}

    def check_sheet(self, sheet_id: str) -> dict[str, Any]:
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            sheet = next((s for s in state["sheets"] if s["sheet_id"] == sheet_id), None)
            if sheet is None:
                return {"ok": False, "message": f"差异定位单 {sheet_id} 不存在"}
            issues = check_sheet(state, sheet)
            check = {"at": _now(), "passed": not issues, "issues": issues,
                     "map_revision": state["map_revision"],
                     "frozen_map_revision": sheet.get("frozen_map_revision")}
            sheet.setdefault("checks", []).append(check)
            if issues and sheet["status"] != "已签字":
                sheet["status"] = "核对失败"
            self._sheet_event(
                sheet,
                "依据核对",
                "核对通过" if not issues else "核对失败：" + issues[0]["message"][:120],
            )
            return {
                "ok": True,
                "passed": not issues,
                "message": "依据核对通过" if not issues else "依据核对失败：旧句对应关系已变化",
                "issues": issues,
                "check": check,
                "sheet": dict(sheet),
            }

    def sign_sheet(self, sheet_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            sheet = next((s for s in state["sheets"] if s["sheet_id"] == sheet_id), None)
            if sheet is None:
                return {"ok": False, "message": f"差异定位单 {sheet_id} 不存在"}
            if sheet["status"] == "已签字":
                return {"ok": False, "message": "该差异定位单已签字确认"}
            if payload.get("opinion"):
                sheet["opinion"] = str(payload["opinion"]).strip()
            if not sheet.get("opinion"):
                return {"ok": False, "message": "缺少复核意见，无法签字确认"}

            issues = check_sheet(state, sheet)
            sheet.setdefault("checks", []).append(
                {"at": _now(), "passed": not issues, "issues": issues,
                 "map_revision": state["map_revision"],
                 "frozen_map_revision": sheet.get("frozen_map_revision"),
                 "stage": "sign"}
            )
            if issues:
                sheet["status"] = "核对失败"
                self._sheet_event(sheet, "签字被拦截", "依据核对未通过，不能签字："
                                  + issues[0]["code"])
                self._event(state, "check_failed", "差异单签字核对失败",
                            f"{sheet_id}：{issues[0]['message'][:160]}")
                return {
                    "ok": False,
                    "reason_code": issues[0]["code"],
                    "message": "该差异定位单当前不能签字：" + issues[0]["message"],
                    "issues": issues,
                    "sheet": dict(sheet),
                }

            # 核对通过：完成复核确认，冻结乙版所选正文段快照。
            target = segment_by_id(state, sheet["target_segment_id"])
            if target is None or target["channel"] != "正文":
                return {"ok": False, "message": "结论适用段落不是可用的正文段，无法确认"}
            conclusion = str(payload.get("conclusion") or "").strip() or CONFIRM_CONCLUSION
            sheet["conclusion"] = conclusion
            sheet["status"] = "已签字"
            sheet["signed_at"] = _now()
            if sheet.get("signature_request"):
                sheet["signature_request"]["status"] = "已签署"
                sheet["signature_request"]["signed_at"] = _now()

            review = next((r for r in state["reviews"] if r["review_id"] == sheet["review_id"]), None)
            if review is None:
                review = {
                    "review_id": f"REVI-VC-{datetime.now().strftime('%H%M%S')}",
                    "sheet_id": sheet["sheet_id"],
                    "compare_no": sheet.get("compare_no"),
                    "contract_id": state["contract"]["contract_id"],
                    "created_at": _now(),
                }
                state["reviews"].append(review)
            review.update(
                {
                    "status": "已确认",
                    "segment_id": target["segment_id"],
                    "channel": "正文",
                    "version_label": "乙版",
                    "opinion": sheet["opinion"],
                    "conclusion": conclusion,
                    "assignee": state["contract"].get("reviewer", "林复核"),
                    "confirmed_at": _now(),
                    "risk_level": target["risk_level"],
                    "snapshot": {
                        "frozen_at": _now(),
                        "version_id": target["version_id"],
                        "version_label": "乙版",
                        "channel": "正文",
                        "segment_id": target["segment_id"],
                        "container": target["container"],
                        "title": target["title"],
                        "text": target["text"],
                        "risk_level": target["risk_level"],
                        "risk_score": target.get("risk_score"),
                        "derived_from": target["derived_from"],
                        "old_sentence": next(
                            (o for o in state["old_sentences"] if o["old_id"] == target["derived_from"]),
                            None,
                        ),
                        "basis": target.get("basis", []),
                        "opinion": sheet["opinion"],
                        "conclusion": conclusion,
                        "sheet_id": sheet["sheet_id"],
                    },
                }
            )
            target["review_state"] = "已确认"
            target["assignee"] = review["assignee"]
            target["confirmed_at"] = _now()

            self._sheet_event(sheet, "签字确认",
                              f"复核确认完成；结论适用乙版正文拆分段 {target['segment_id']}"
                              f"《{target['title']}》（{target['risk_level']}），快照已冻结。")
            self._event(state, "confirmed", "复核确认完成",
                        f"差异单 {sheet_id} 已签字；结论绑定正文段 {target['segment_id']}，"
                        "乙版原文与旧等级已冻结，可供旧复核回查。")
            mirror_review = dict(review)

        self._mirror_review(mirror_review)
        return {
            "ok": True,
            "message": "复核确认完成：结论已指明适用的乙版正文拆分段，乙版原文与等级已冻结",
            "sheet": self.get_sheet(sheet_id),
            "review": self.lookback(mirror_review["review_id"]),
        }

    def reopen_sheet(self, sheet_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            sheet = next((s for s in state["sheets"] if s["sheet_id"] == sheet_id), None)
            if sheet is None:
                return {"ok": False, "message": f"差异定位单 {sheet_id} 不存在"}
            if sheet["status"] == "已签字":
                return {"ok": False, "message": "已签字确认的差异单不能重开；如需变更请走新的修订复核"}

            # 关键不变量：重开只刷新依据冻结，不允许把适用段改到附件。
            wanted = payload.get("target_segment_id")
            if wanted and wanted != sheet["target_segment_id"]:
                target = segment_by_id(state, wanted)
                if target is None or target["channel"] != "正文":
                    return {
                        "ok": False,
                        "message": "重开差异单时适用段落必须仍是原先选中的正文段；"
                                   "原意见不能被送到附件段落。",
                    }
                sheet["target_segment_id"] = wanted
            target = segment_by_id(state, sheet["target_segment_id"])
            if target is None or target["channel"] != "正文":
                return {"ok": False, "message": "原选中的正文段落不可用，无法重开"}

            sheet["status"] = "草稿"
            sheet["reopen_count"] = int(sheet.get("reopen_count", 0)) + 1
            sheet["frozen_map_revision"] = state["map_revision"]
            sheet["frozen_links"] = [s["segment_id"] for s in group_links_safe(state, target["derived_from"])]
            sheet["target_snapshot"] = {
                "segment_id": target["segment_id"],
                "version_label": target["version_label"],
                "channel": target["channel"],
                "container": target["container"],
                "title": target["title"],
                "text": target["text"],
                "risk_level": target["risk_level"],
            }
            if sheet.get("signature_request"):
                sheet["signature_request"]["status"] = "已失效（差异单重开）"
            review = next((r for r in state["reviews"] if r["review_id"] == sheet["review_id"]), None)
            if review is not None:
                review["status"] = "待确认"
                review["segment_id"] = target["segment_id"]
                review["channel"] = "正文"
                if payload.get("opinion"):
                    review["opinion"] = str(payload["opinion"]).strip()
                    sheet["opinion"] = review["opinion"]
            self._sheet_event(
                sheet, "重开差异单",
                f"第 {sheet['reopen_count']} 次重开；原意见（{len(sheet.get('opinion', ''))} 字）"
                f"仍回到所选正文段 {target['segment_id']}，未改送附件；依据冻结刷新至 "
                f"r{sheet['frozen_map_revision']}（含迟到附件新对应关系）。",
            )
            self._event(state, "reopen", "差异单重开，原意见回到所选正文",
                        f"{sheet_id} 重开，适用段保持 {target['segment_id']}（正文）。")
            return {"ok": True, "message": "差异单已重开：原意见仍绑定所选正文段，依据已按当前对应关系刷新",
                    "sheet": dict(sheet)}

    def assign_segment(self, segment_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            segment = segment_by_id(state, segment_id)
            if segment is None:
                return {"ok": False, "message": f"段落 {segment_id} 不存在"}
            if segment["channel"] != "正文" and not payload.get("allow_attachment"):
                return {"ok": False, "message": "复核指派面向正文拆分段；附件依据段通过版本对照核对，不单独指派结论"}
            assignee = str(payload.get("assignee") or state["contract"].get("reviewer") or "林复核")
            segment["review_state"] = "已指派"
            segment["assignee"] = assignee
            segment["assigned_at"] = _now()

            # 与该段关联的既有复核（种子单绑定 BODY-01）优先复用，否则新建。
            review = next(
                (r for r in state["reviews"] if r.get("segment_id") == segment_id and r["status"] != "已确认"),
                None,
            )
            created = False
            if review is None:
                review = {
                    "review_id": f"REVI-VC-{len(state['reviews']) + 1:03d}",
                    "sheet_id": payload.get("sheet_id") or None,
                    "compare_no": payload.get("compare_no") or "COMP-DIFF-2026-001",
                    "contract_id": state["contract"]["contract_id"],
                    "status": "待确认",
                    "segment_id": segment_id,
                    "channel": segment["channel"],
                    "version_label": segment["version_label"],
                    "opinion": str(payload.get("opinion") or "").strip(),
                    "conclusion": "",
                    "assignee": assignee,
                    "snapshot": None,
                    "created_at": _now(),
                    "confirmed_at": None,
                }
                state["reviews"].append(review)
                created = True
            else:
                review["status"] = "待确认"
                review["assignee"] = assignee
                if payload.get("opinion"):
                    review["opinion"] = str(payload["opinion"]).strip()
            self._event(
                state, "assign", "分段复核指派",
                f"仅指派 {segment['version_label']}{segment['channel']}段 {segment_id}"
                f"《{segment['title']}》给 {assignee}；其余段落状态保持不变。",
            )
            untouched = [
                {"segment_id": s["segment_id"], "title": s["title"],
                 "channel": s["channel"], "review_state": s["review_state"]}
                for s in state["segments"]
                if s["segment_id"] != segment_id
            ]
            mirror_review = dict(review)
            result = {
                "ok": True,
                "message": f"已指派 {segment_id} 复核；其他段落状态未改动",
                "segment": dict(segment),
                "review": dict(review),
                "created": created,
                "untouched_segments": untouched,
            }

        self._mirror_review(mirror_review)
        return result

    def arrive_late_attachment(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        late_id = payload.get("segment_id") or "SEG-B-ATT-LATE"
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            segment = segment_by_id(state, late_id)
            if segment is None:
                return {"ok": False, "message": f"迟到附件段 {late_id} 不存在"}
            if segment.get("arrived"):
                return {"ok": True, "message": "迟到附件此前已到达，对应关系未重复变更",
                        "map_revision": state["map_revision"], "segment": dict(segment)}
            segment["arrived"] = True
            segment["arrived_at"] = _now()
            state["map_revision"] = int(state.get("map_revision", 1)) + 1
            affected = []
            for sheet in state["sheets"]:
                issues = check_sheet(state, sheet)
                if sheet["status"] != "已签字":
                    affected.append({
                        "sheet_id": sheet["sheet_id"],
                        "status": sheet["status"],
                        "check_passed": not issues,
                        "reason_code": issues[0]["code"] if issues else None,
                        "reason": issues[0]["message"] if issues else None,
                    })
            self._event(
                state, "late_attachment", "迟到附件到达，旧句对应关系改变",
                f"附件段 {late_id}《{segment['title']}》到达，为旧句 {segment['derived_from']} "
                f"新增 {segment['risk_level']} 同级证据；映射版本推进至 r{state['map_revision']}，"
                f"受影响差异单：{', '.join(a['sheet_id'] for a in affected) or '无'}。",
            )
            return {
                "ok": True,
                "message": "迟到附件已补入：同一旧句新增同级证据，对应关系已变更，在途差异单的依据核对将不通过",
                "map_revision": state["map_revision"],
                "fingerprint": mapping_fingerprint(state),
                "segment": dict(segment),
                "affected_sheets": affected,
                "groups": mapping_groups(state),
            }

    def add_version_c(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            existing = next((v for v in state["versions"] if v["code"] == "丙"), None)
            if existing is not None and not payload.get("force"):
                return {"ok": True, "message": "丙版已存在", "version": dict(existing),
                        "versions": [dict(v) for v in state["versions"]]}
            version = {
                "version_id": "V-C",
                "label": "丙版",
                "code": "丙",
                "status": "最新版",
                "created_at": _now()[:10],
                "summary": str(payload.get("summary") or
                               "复核确认完成后新增丙版：赔偿以补充协议为准，正文不再约定无条件赔偿。"),
            }
            state["versions"].append(version)
            if not any(s["version_id"] == "V-C" for s in state["segments"]):
                state["segments"].append({
                    "segment_id": "SEG-C-BODY-01", "version_id": "V-C", "version_label": "丙版",
                    "channel": "正文", "container": "丙版正文 第8.1条 赔偿安排",
                    "title": "赔偿以补充协议为准",
                    "text": C_VERSION_TEXT,
                    "derived_from": BODY_TARGET_ID, "derived_from_old": "OLD-COMP-01",
                    "lineage": "丙版再修订",
                    "lineage_note": "乙版复核确认后新增丙版，对所选正文段再次修订；不影响旧复核快照。",
                    "risk_level": "低风险", "risk_score": 0.22,
                    "basis": [
                        {"kind": "模型依据", "title": "NLP风险判定（丙版）",
                         "detail": "赔偿完全交由补充协议且正文不再保留无条件责任，判定低风险，置信度0.81。"},
                        {"kind": "关键词依据", "title": "关键词库 KW-COMP-02",
                         "detail": "仅出现「赔偿」，无强风险组合。"},
                    ],
                    "moved_from": None, "arrived": True,
                    "review_state": "未指派", "assignee": None, "assigned_at": None,
                })
            self._event(state, "version_c", "新增丙版",
                        "复核确认完成后登记丙版；旧复核回查仍读取乙版冻结快照，不受丙版影响。")
            return {"ok": True, "message": "丙版已新增；旧复核仍可回查乙版原文与旧等级",
                    "version": dict(version), "versions": [dict(v) for v in state["versions"]],
                    "groups": mapping_groups(state)}

    def restore_original(self, segment_id: str) -> dict[str, Any]:
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            segment = segment_by_id(state, segment_id)
            if segment is None:
                return {"ok": False, "message": f"段落 {segment_id} 不存在"}
            moved_from = segment.get("moved_from")
            if not moved_from:
                return {"ok": False, "message": f"段落 {segment_id} 不是移动条款，没有移动前原文"}
            segment.setdefault("restore_history", []).append({"at": _now(), "action": "查看/恢复移动前原文"})
            self._event(
                state, "restore", "移动条款回到移动前原文",
                f"{segment_id}《{segment['title']}》可回溯至 {moved_from['version_label']}"
                f"{moved_from['channel']} {moved_from.get('container', '')} 的原文。",
            )
            return {
                "ok": True,
                "message": "已取回该条款移动前的甲版原文",
                "segment_id": segment_id,
                "segment_title": segment["title"],
                "original": moved_from,
                "original_text": moved_from["text"],
            }

    def create_sheet(self, payload: dict[str, Any]) -> dict[str, Any]:
        target_id = payload.get("target_segment_id") or BODY_TARGET_ID
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            state = records[0]
            target = segment_by_id(state, target_id)
            if target is None:
                return {"ok": False, "message": f"适用段落 {target_id} 不存在"}
            sheet_no = payload.get("sheet_id") or f"DL-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            if any(s["sheet_id"] == sheet_no for s in state["sheets"]):
                return {"ok": False, "message": f"差异定位单 {sheet_no} 已存在"}
            old_id = target["derived_from"]
            sheet = {
                "sheet_id": sheet_no,
                "compare_id": payload.get("compare_id"),
                "compare_no": payload.get("compare_no") or "COMP-DIFF-2026-001",
                "contract_id": state["contract"]["contract_id"],
                "title": payload.get("title") or f"{state['versions'][0]['label']}→{target['version_label']} 条款差异定位单",
                "source_version": state["versions"][0]["label"],
                "target_version": target["version_label"],
                "status": "草稿",
                "target_segment_id": target["segment_id"],
                "target_channel": target["channel"],
                "target_snapshot": {
                    "segment_id": target["segment_id"],
                    "version_label": target["version_label"],
                    "channel": target["channel"],
                    "container": target["container"],
                    "title": target["title"],
                    "text": target["text"],
                    "risk_level": target["risk_level"],
                },
                "opinion": str(payload.get("opinion") or "").strip(),
                "conclusion": "",
                "frozen_map_revision": state["map_revision"],
                "frozen_links": [s["segment_id"] for s in group_links_safe(state, old_id)],
                "signature_request": None,
                "checks": [],
                "reopen_count": 0,
                "review_id": f"REVI-VC-{len(state['reviews']) + 1:03d}",
                "created_at": _now(),
                "updated_at": _now(),
                "history": [{"at": _now(), "action": "创建差异定位单",
                             "detail": f"从版本比对结果发起，选定适用段 {target['segment_id']}。"}],
            }
            state["sheets"].append(sheet)
            state["reviews"].append({
                "review_id": sheet["review_id"],
                "sheet_id": sheet["sheet_id"],
                "compare_no": sheet["compare_no"],
                "contract_id": sheet["contract_id"],
                "status": "待确认",
                "segment_id": target["segment_id"],
                "channel": target["channel"],
                "version_label": target["version_label"],
                "opinion": sheet["opinion"],
                "conclusion": "",
                "assignee": state["contract"].get("reviewer", "林复核"),
                "snapshot": None,
                "created_at": _now(),
                "confirmed_at": None,
            })
            self._event(state, "sheet", "新建差异定位单",
                        f"{sheet_no} 从比对结果发起，适用段 {target['segment_id']}。")
            return {"ok": True, "message": "差异定位单已创建", "sheet": dict(sheet)}

    def reset_scenario(self) -> dict[str, Any]:
        """恢复 canonical 初始场景（验收/演示重放用）。"""
        bundle = build_initial_state()
        with store.edit(STATE_KEY):
            records = store.rows(STATE_KEY)
            records.clear()
            records.append(bundle)
        # 清理本场景镜像到通用复核模块的记录。
        with store.edit(REVIEW_MODULE):
            rows = store.rows(REVIEW_MODULE)
            kept = [r for r in rows if not str(r.get("复核编号", "")).startswith("REVI-VC-")]
            rows[:] = kept
        return {"ok": True, "message": "场景已重置为甲→乙初始状态", "state": self.state_snapshot()}


def group_links_safe(state: dict[str, Any], old_id: str) -> list[dict[str, Any]]:
    from app.scenario import group_links

    return group_links(state, old_id)


def state_reviewer(review: dict[str, Any]) -> str:
    return review.get("assignee") or "林复核"


version_review_service = VersionReviewService()
