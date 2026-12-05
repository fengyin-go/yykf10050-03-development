"""版本对照复核场景验收测试：

按业务脚本顺序覆盖：
- 版本对照视图展示正文/附件对应依据与各自等级；
- 移动条款可回到移动前原文；
- 两段含「赔偿」的正文只指派其中一段，另一段状态不动；
- 迟到附件改变旧句对应关系后，旧差异定位单不能签字并给出原因；
- 重开差异单后原意见仍回到所选正文段（不得送到附件），随后签字确认并冻结分段快照；
- 新增丙版后，旧复核回查仍能看到乙版原文与旧等级。
"""
from __future__ import annotations

import pytest

from app.scenario import (
    BODY_TARGET_ID,
    NEGOTIATE_TEXT,
    OLD_COMP_TEXT,
    SEED_REVIEW_ID,
    SEED_SHEET_ID,
)
from app.services import version_review as vr_mod


@pytest.fixture
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKBENCH_DB", str(tmp_path / "vc-scenario.sqlite3"))
    from app.store import Store

    fresh_store = Store()
    monkeypatch.setattr(vr_mod, "store", fresh_store)
    return vr_mod.VersionReviewService()


def _run_full_script(svc):
    """按题面脚本走完整条链路，返回各步结果。"""
    out: dict[str, object] = {}

    mapping = svc.mapping_view()
    out["mapping"] = mapping

    # 第二步：两段正文都含赔偿，仅指派选中的乙版正文段。
    assign = svc.assign_segment(BODY_TARGET_ID, {"assignee": "林复核"})
    out["assign"] = assign

    # 第三步：旧单确认乙版正文期间补入迟到附件。
    late = svc.arrive_late_attachment()
    out["late"] = late

    sign_blocked = svc.sign_sheet(SEED_SHEET_ID, {})
    out["sign_blocked"] = sign_blocked

    reopen = svc.reopen_sheet(SEED_SHEET_ID, {})
    out["reopen"] = reopen

    sign_ok = svc.sign_sheet(SEED_SHEET_ID, {})
    out["sign_ok"] = sign_ok

    add_c = svc.add_version_c({})
    out["add_c"] = add_c

    lookback = svc.lookback(SEED_REVIEW_ID)
    out["lookback"] = lookback

    restore = svc.restore_original("SEG-B-ATT-01")
    out["restore"] = restore
    return out


class TestVersionCompareScenario:
    def test_mapping_view_shows_body_attachment_basis_and_levels(self, svc):
        mapping = svc.mapping_view()
        group = next(g for g in mapping["groups"] if g["old_sentence"]["old_id"] == "OLD-COMP-01")
        assert group["old_sentence"]["risk_level"] == "高风险"
        assert group["old_sentence"]["text"] == OLD_COMP_TEXT

        by_id = {link["segment_id"]: link for link in group["links"]}
        body = by_id[BODY_TARGET_ID]
        att = by_id["SEG-B-ATT-01"]
        assert body["channel"] == "正文"
        assert body["risk_level"] == "中风险"
        assert "协商" in body["text"] and "赔偿" in body["text"]
        assert len(body["basis"]) >= 2
        assert any(b["kind"] == "模型依据" for b in body["basis"])

        assert att["channel"] == "附件"
        assert att["risk_level"] == "高风险"  # 移动原文保留旧等级
        assert att["text"] == OLD_COMP_TEXT
        assert att["moved_from"]["text"] == OLD_COMP_TEXT
        assert len(att["basis"]) >= 2

        # 迟到附件未到达前不出现在对照视图中。
        assert "SEG-B-ATT-LATE" not in by_id

    def test_moved_clause_can_restore_pre_move_original(self, svc):
        result = svc.restore_original("SEG-B-ATT-01")
        assert result["ok"] is True
        assert result["original_text"] == OLD_COMP_TEXT
        assert "甲版" in result["original"]["version_label"]
        assert result["original"]["channel"] == "正文"

    def test_assign_only_one_compensation_body_segment(self, svc):
        result = svc.assign_segment(BODY_TARGET_ID, {"assignee": "林复核"})
        assert result["ok"] is True
        assert result["segment"]["review_state"] == "已指派"

        state = svc.state_snapshot()
        states = {s["segment_id"]: s["review_state"] for s in state["segments"]}
        assert states[BODY_TARGET_ID] == "已指派"
        # 另一段同样含「赔偿」的正文状态保持不动。
        assert states["SEG-B-BODY-02"] == "未指派"
        assert states["SEG-B-ATT-01"] == "未指派"

        # 通用人工复核模块出现镜像记录，且指向所选正文段。
        mirror = next(
            r for r in vr_mod.store.rows("review") if r["复核编号"] == SEED_REVIEW_ID
        )
        assert mirror["status"] == "待确认"
        assert mirror["workflow"]["segment_id"] == BODY_TARGET_ID
        assert mirror["workflow"]["channel"] == "正文"

    def test_check_passes_before_late_attachment(self, svc):
        result = svc.check_sheet(SEED_SHEET_ID)
        assert result["passed"] is True
        assert result["issues"] == []

    def test_late_attachment_blocks_old_sheet_sign_with_reason(self, svc):
        svc.arrive_late_attachment()
        check = svc.check_sheet(SEED_SHEET_ID)
        assert check["passed"] is False
        codes = [i["code"] for i in check["issues"]]
        assert "CORRESPONDENCE_CHANGED" in codes
        message = check["issues"][0]["message"]
        assert "迟到" in message and "SEG-B-ATT-LATE" in message
        assert BODY_TARGET_ID in message and "原文未变" in message

        blocked = svc.sign_sheet(SEED_SHEET_ID, {})
        assert blocked["ok"] is False
        assert blocked["reason_code"] == "CORRESPONDENCE_CHANGED"
        assert svc.get_sheet(SEED_SHEET_ID)["status"] == "核对失败"

    def test_reopen_keeps_opinion_on_selected_body_and_sign_succeeds(self, svc):
        svc.assign_segment(BODY_TARGET_ID, {})
        svc.arrive_late_attachment()
        blocked = svc.sign_sheet(
            SEED_SHEET_ID,
            {"opinion": "原意见：结论仅适用乙版正文 SEG-B-BODY-01 第8.1条「协商补充」段，不送附件。"},
        )
        assert blocked["ok"] is False

        # 试图把重开后的适用段改到附件必须被拒绝。
        hijack = svc.reopen_sheet(SEED_SHEET_ID, {"target_segment_id": "SEG-B-ATT-01"})
        assert hijack["ok"] is False
        sheet_before = svc.get_sheet(SEED_SHEET_ID)
        assert sheet_before["target_segment_id"] == BODY_TARGET_ID
        assert sheet_before["target_channel"] == "正文"
        assert "乙版正文" in sheet_before["opinion"]

        reopened = svc.reopen_sheet(SEED_SHEET_ID, {})
        assert reopened["ok"] is True
        sheet = reopened["sheet"]
        assert sheet["target_segment_id"] == BODY_TARGET_ID
        assert sheet["target_channel"] == "正文"
        assert sheet["reopen_count"] == 1
        # 冻结依据已刷新到包含迟到附件的新对应关系。
        assert "SEG-B-ATT-LATE" in sheet["frozen_links"]
        assert sheet["frozen_map_revision"] == 2
        # 原意见没有丢、也没有被送到附件。
        assert "SEG-B-BODY-01" in sheet["opinion"]

        confirmed = svc.sign_sheet(SEED_SHEET_ID, {})
        assert confirmed["ok"] is True, confirmed.get("message")
        lookback = confirmed["review"]
        assert lookback["status"] == "已确认"
        snap = lookback["snapshot"]
        assert snap["segment_id"] == BODY_TARGET_ID
        assert snap["channel"] == "正文"
        assert snap["version_label"] == "乙版"
        assert snap["text"] == NEGOTIATE_TEXT
        assert snap["risk_level"] == "中风险"
        assert BODY_TARGET_ID in lookback["conclusion"]

        state = svc.state_snapshot()
        target = next(s for s in state["segments"] if s["segment_id"] == BODY_TARGET_ID)
        assert target["review_state"] == "已确认"
        mirror = next(r for r in vr_mod.store.rows("review") if r["复核编号"] == SEED_REVIEW_ID)
        assert mirror["status"] == "已确认"
        assert mirror["workflow"]["segment_id"] == BODY_TARGET_ID

    def test_add_version_c_and_lookback_preserves_b_snapshot(self, svc):
        out = _run_full_script(svc)
        assert out["add_c"]["ok"] is True
        lookback = svc.lookback(SEED_REVIEW_ID)
        assert lookback is not None and lookback["snapshot"] is not None
        snap = lookback["snapshot"]
        assert snap["version_label"] == "乙版"
        assert snap["text"] == NEGOTIATE_TEXT
        assert snap["risk_level"] == "中风险"

        state = svc.state_snapshot()
        assert [v["label"] for v in state["versions"]] == ["甲版", "乙版", "丙版"]
        c_seg = next(s for s in state["segments"] if s["segment_id"] == "SEG-C-BODY-01")
        assert c_seg["version_label"] == "丙版"
        # 丙版加入后，旧快照一字不改。
        assert svc.lookback(SEED_REVIEW_ID)["snapshot"]["text"] == NEGOTIATE_TEXT

    def test_full_acceptance_script_order(self, svc):
        out = _run_full_script(svc)

        mapping = out["mapping"]
        group = next(g for g in mapping["groups"] if g["old_sentence"]["old_id"] == "OLD-COMP-01")
        assert {s["segment_id"] for s in group["links"]} == {
            BODY_TARGET_ID, "SEG-B-ATT-01",
        }  # 初始视图不含迟到段

        assert out["assign"]["ok"] is True
        assert out["late"]["map_revision"] == 2
        assert out["sign_blocked"]["ok"] is False
        assert out["sign_blocked"]["reason_code"] == "CORRESPONDENCE_CHANGED"
        assert out["reopen"]["ok"] is True
        assert out["sign_ok"]["ok"] is True
        assert out["add_c"]["ok"] is True
        assert out["lookback"]["snapshot"]["segment_id"] == BODY_TARGET_ID
        assert out["restore"]["original_text"] == OLD_COMP_TEXT

        # 重置后回到初始场景，可再次演示；镜像复核记录已清理。
        reset = svc.reset_scenario()
        assert reset["ok"] is True
        fresh = svc.state_snapshot()
        assert fresh["map_revision"] == 1
        assert fresh["sheets"][0]["status"] == "待签字"
        vc_mirrors = [
            r for r in vr_mod.store.rows("review")
            if str(r.get("复核编号", "")).startswith("REVI-VC-")
        ]
        assert vc_mirrors == []


class TestRouterRegistration:
    def test_version_review_routes_registered(self):
        from app.main import app

        paths = set(app.openapi()["paths"].keys())
        for path in [
            "/api/version-review/state",
            "/api/version-review/mapping",
            "/api/version-review/sheets",
            "/api/version-review/sheets/{sheet_id}/sign",
            "/api/version-review/sheets/{sheet_id}/reopen",
            "/api/version-review/segments/{segment_id}/assign",
            "/api/version-review/segments/{segment_id}/restore-original",
            "/api/version-review/attachments/late-arrive",
            "/api/version-review/versions/add-c",
            "/api/version-review/reviews/{review_id}/lookback",
        ]:
            assert path in paths, path
