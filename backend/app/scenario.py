"""版本对照复核场景的 canonical 数据与纯逻辑。

业务主线（与验收脚本一一对应）：

1. 甲版旧句「无条件赔偿」在乙版被拆分：赔偿原文整体移入乙版附件一（移动原文，
   保留高风险旧等级），乙版正文第 8.1 条改写为「协商补充」（新段，本次中风险）；
   乙版正文第 8.2 条是另一段含「赔偿」的直接损失条款。
2. 同一旧句 OLD-COMP-01 同时映成正文段与附件段，版本对照视图按旧句聚合，
   展示每一段的对应依据与各自风险等级。
3. 复核者选中乙版正文 SEG-B-BODY-01，旧差异定位单 DL-2026-001 的签字请求在途；
   此时迟到附件 SEG-B-ATT-LATE 到达，为同一旧句补上另一条同级（高风险）证据，
   映射版本推进，定位单冻结的对应关系过期，依据核对失败、不能直接签字。
4. 重开差异单后，原复核意见仍绑定所选正文段（绝不改送附件），重新核对并签字确认，
   结论必须指明适用的拆分后段落；确认时冻结乙版原文与旧等级快照。
5. 确认后新增丙版；旧复核回查只读取冻结快照，仍能看到乙版原文和旧等级。
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

CONTRACT_ID = "HT-2026-0317"
CONTRACT_NAME = "瑞丰供应—恒泰制造设备采购合同"
SEED_SHEET_ID = "DL-2026-001"
SEED_REVIEW_ID = "REVI-VC-2026-001"
LATE_SEGMENT_ID = "SEG-B-ATT-LATE"
BODY_TARGET_ID = "SEG-B-BODY-01"

# 甲版旧句原文（被移动/拆分的源头）
OLD_COMP_TEXT = (
    "乙方违反本合同约定的，应向甲方承担无条件赔偿责任，赔偿范围包括甲方的全部实际损失、"
    "可得利益损失及维权合理费用，不以甲方举证实际损失为限。"
)
OLD_DIRECT_TEXT = (
    "当事人一方不履行合同义务或者履行合同义务不符合约定，给对方造成损失的，"
    "应当赔偿对方由此所受到的直接损失。"
)

NEGOTIATE_TEXT = (
    "关于赔偿责任与赔偿范围，双方同意先行协商并签订书面补充协议；协商一致前，"
    "任何一方不得直接主张本条款项下的赔偿。协商不成的，依照法律规定确定赔偿范围。"
)
DIRECT_BODY_TEXT = (
    "任何一方违反本合同约定给对方造成损失的，应赔偿守约方因此遭受的直接损失；"
    "赔偿范围不包括间接损失与可得利益。"
)
LATE_ATTACHMENT_TEXT = (
    "本承诺函系乙方就上述赔偿事项另行出具：乙方确认其赔偿责任为无条件责任，"
    "不因正文第8.1条约定的协商程序而减免；本函与附件一《赔偿条款迁移页》具有同等证据效力。"
)
C_VERSION_TEXT = (
    "赔偿事宜以双方后续签署的补充协议约定为准；本合同正文不再约定无条件赔偿，"
    "附件中的迁移条款仅作修订溯源，不单独作为索赔依据。"
)

SEED_OPINION = (
    "乙版正文第8.1条已将甲版「无条件赔偿」改写为「协商补充」，强风险表述移除，"
    "本次风险等级由高风险降为中风险；本意见仅适用于拆分后的乙版正文段 SEG-B-BODY-01，"
    "附件一迁移的无条件赔偿原文（高风险）另行核对，不作为本结论适用段落。"
)

CONFIRM_CONCLUSION = (
    "复核结论适用于乙版正文拆分段 SEG-B-BODY-01《赔偿事项协商补充》（第8.1条，"
    "本次风险等级：中风险；溯源旧句 OLD-COMP-01「无条件赔偿」）：同意模型对该新段的"
    "中风险评定，按协商补充口径办理；不适用于附件迁移段及迟到附件段。"
)


def _basis_model(title: str, detail: str) -> dict[str, str]:
    return {"kind": "模型依据", "title": title, "detail": detail}


def _basis_keyword(title: str, detail: str) -> dict[str, str]:
    return {"kind": "关键词依据", "title": title, "detail": detail}


def _basis_statute(title: str, detail: str) -> dict[str, str]:
    return {"kind": "法规依据", "title": title, "detail": detail}


def build_initial_state() -> dict[str, Any]:
    """构造完整的初始场景状态（甲版已归档、乙版已完成移动/改写、迟到附件未到达）。"""
    old_sentences: list[dict[str, Any]] = [
        {
            "old_id": "OLD-COMP-01",
            "version_id": "V-A",
            "version_label": "甲版",
            "channel": "正文",
            "container": "甲版正文 第八条 违约责任 · 第1款",
            "title": "无条件赔偿（旧句）",
            "text": OLD_COMP_TEXT,
            "risk_level": "高风险",
            "risk_score": 0.93,
            "basis": [
                _basis_model(
                    "NLP风险判定",
                    "命中强风险表述「无条件赔偿」「不以甲方举证实际损失为限」，判定高风险，置信度0.93。",
                ),
                _basis_keyword("关键词库 KW-COMP-01", "「无条件」权重0.60、「赔偿」权重0.30，合计强匹配。"),
                _basis_statute(
                    "《民法典》第五百八十四条",
                    "损失赔偿额应相当于违约造成的损失；「无条件、不以举证为限」的约定在争议中可能被请求调整。",
                ),
            ],
        },
        {
            "old_id": "OLD-COMP-02",
            "version_id": "V-A",
            "version_label": "甲版",
            "channel": "正文",
            "container": "甲版正文 第八条 违约责任 · 第2款",
            "title": "直接损失赔偿（旧句）",
            "text": OLD_DIRECT_TEXT,
            "risk_level": "中风险",
            "risk_score": 0.46,
            "basis": [
                _basis_model("NLP风险判定", "一般违约赔偿表述，范围限定为直接损失，判定中风险，置信度0.71。"),
                _basis_keyword("关键词库 KW-COMP-02", "命中「赔偿」「直接损失」，常规风险权重。"),
                _basis_statute("《民法典》第五百八十四条", "赔偿范围以实际损失为限，表述与法律一般规定一致。"),
            ],
        },
    ]

    segments: list[dict[str, Any]] = [
        {
            "segment_id": BODY_TARGET_ID,
            "version_id": "V-B",
            "version_label": "乙版",
            "channel": "正文",
            "container": "乙版正文 第8.1条 违约责任 · 赔偿事项协商补充",
            "title": "赔偿事项协商补充",
            "text": NEGOTIATE_TEXT,
            "derived_from": "OLD-COMP-01",
            "lineage": "改写拆分",
            "lineage_note": "由甲版 OLD-COMP-01 拆分改写：保留赔偿主题，删除「无条件」等强风险表述。",
            "risk_level": "中风险",
            "risk_score": 0.58,
            "basis": [
                _basis_model(
                    "NLP风险判定（本次新评）",
                    "改写后含「赔偿」但以协商程序为前置，无无条件责任表述，判定中风险，置信度0.66。",
                ),
                _basis_keyword("关键词库 KW-COMP-02", "保留「赔偿」关键词；「无条件」强风险词已移除。"),
                _basis_statute(
                    "《民法典》第五百四十三条、第五百八十四条",
                    "当事人可协商变更合同；赔偿范围依法律规定确定，协商补充安排具有合法性。",
                ),
                {"kind": "同源对照依据", "title": "旧句映射 OLD-COMP-01", "detail": "与甲版无条件赔偿旧句语义同源，属同一旧句的拆分新段。"},
            ],
            "moved_from": None,
            "arrived": True,
            "review_state": "未指派",
            "assignee": None,
            "assigned_at": None,
        },
        {
            "segment_id": "SEG-B-BODY-02",
            "version_id": "V-B",
            "version_label": "乙版",
            "channel": "正文",
            "container": "乙版正文 第8.2条 违约责任 · 直接损失赔偿",
            "title": "直接损失赔偿",
            "text": DIRECT_BODY_TEXT,
            "derived_from": "OLD-COMP-02",
            "lineage": "延续保留",
            "lineage_note": "由甲版 OLD-COMP-02 延续，另加「不包括间接损失与可得利益」的限缩。",
            "risk_level": "中风险",
            "risk_score": 0.44,
            "basis": [
                _basis_model("NLP风险判定（本次新评）", "直接损失赔偿且明确排除间接损失，判定中风险偏低，置信度0.74。"),
                _basis_keyword("关键词库 KW-COMP-02", "命中「赔偿」「直接损失」，无强风险组合。"),
                _basis_statute("《民法典》第五百八十四条", "与法定赔偿范围一致。"),
            ],
            "moved_from": None,
            "arrived": True,
            "review_state": "未指派",
            "assignee": None,
            "assigned_at": None,
        },
        {
            "segment_id": "SEG-B-ATT-01",
            "version_id": "V-B",
            "version_label": "乙版",
            "channel": "附件",
            "container": "乙版附件一《赔偿条款迁移页》",
            "title": "无条件赔偿（自甲版正文移入）",
            "text": OLD_COMP_TEXT,
            "derived_from": "OLD-COMP-01",
            "lineage": "移动原文",
            "lineage_note": "甲版正文 OLD-COMP-01 原文整体移动至附件，文字未作改动。",
            "risk_level": "高风险",
            "risk_score": 0.93,
            "basis": [
                _basis_model("NLP风险判定（随原文保留）", "原文未改，沿甲版高风险判定，置信度0.93。"),
                _basis_keyword("关键词库 KW-COMP-01", "「无条件赔偿」强风险组合完整保留。"),
                _basis_statute("《民法典》第五百八十四条", "无条件赔偿约定仍存在被司法调整的风险。"),
                {"kind": "移动溯源依据", "title": "移动前原文", "detail": "可通过「查看移动前原文」回到甲版正文 OLD-COMP-01 的原始表述。"},
            ],
            "moved_from": {
                "version_id": "V-A",
                "version_label": "甲版",
                "old_id": "OLD-COMP-01",
                "channel": "正文",
                "container": "甲版正文 第八条 违约责任 · 第1款",
                "text": OLD_COMP_TEXT,
            },
            "arrived": True,
            "review_state": "未指派",
            "assignee": None,
            "assigned_at": None,
            "restore_history": [],
        },
        {
            "segment_id": LATE_SEGMENT_ID,
            "version_id": "V-B",
            "version_label": "乙版",
            "channel": "附件",
            "container": "乙版附件二《赔偿承诺函（迟到补送）》",
            "title": "迟到附件 · 同级赔偿证据",
            "text": LATE_ATTACHMENT_TEXT,
            "derived_from": "OLD-COMP-01",
            "lineage": "迟到新增证据",
            "lineage_note": "签字请求在途期间迟到的附件，为同一旧句 OLD-COMP-01 补充另一条高风险同级证据。",
            "risk_level": "高风险",
            "risk_score": 0.90,
            "same_level_as": ["SEG-B-ATT-01"],
            "basis": [
                _basis_model("NLP风险判定（到达后新评）", "承诺函重申无条件责任并声明同等证据效力，判定高风险，置信度0.90。"),
                _basis_keyword("关键词库 KW-COMP-01", "命中「无条件责任」「赔偿」「同等证据效力」。"),
                _basis_statute("《民法典》第五百五十二条、第五百八十四条", "单方承诺可构成债务加入/保证意思表示，赔偿范围仍受法定规则约束。"),
                {"kind": "同源对照依据", "title": "旧句映射 OLD-COMP-01", "detail": "与正文协商补充段、附件一迁移段同源于甲版同一旧句；与附件一同为高风险等级。"},
            ],
            "moved_from": None,
            "arrived": False,
            "arrived_at": None,
            "review_state": "未指派",
            "assignee": None,
            "assigned_at": None,
        },
    ]

    sheet = {
        "sheet_id": SEED_SHEET_ID,
        "compare_id": 4,
        "compare_no": "COMP-DIFF-2026-001",
        "contract_id": CONTRACT_ID,
        "title": "甲版→乙版 赔偿条款拆分差异定位单",
        "source_version": "甲版",
        "target_version": "乙版",
        "status": "待签字",
        "target_segment_id": BODY_TARGET_ID,
        "target_channel": "正文",
        "target_snapshot": {
            "segment_id": BODY_TARGET_ID,
            "version_label": "乙版",
            "channel": "正文",
            "container": "乙版正文 第8.1条 违约责任 · 赔偿事项协商补充",
            "title": "赔偿事项协商补充",
            "text": NEGOTIATE_TEXT,
            "risk_level": "中风险",
        },
        "opinion": SEED_OPINION,
        "conclusion": "",
        "frozen_map_revision": 1,
        "frozen_links": [BODY_TARGET_ID, "SEG-B-ATT-01"],
        "signature_request": {
            "request_id": "SIGN-2026-001",
            "status": "在途",
            "channel": "电子签字请求",
            "created_at": "2026-12-04 15:40:00",
            "note": "复核者选中乙版正文段后发起，签字请求尚在流转中。",
        },
        "checks": [],
        "reopen_count": 0,
        "review_id": SEED_REVIEW_ID,
        "created_at": "2026-12-04 15:36:00",
        "updated_at": "2026-12-04 15:40:00",
        "history": [
            {"at": "2026-12-04 15:36:00", "action": "创建差异定位单",
             "detail": "由版本比对结果 COMP-DIFF-2026-001 发起，定位甲→乙赔偿条款拆分。"},
            {"at": "2026-12-04 15:38:00", "action": "选定适用段落",
             "detail": "复核者选中乙版正文 SEG-B-BODY-01《赔偿事项协商补充》，意见仅适用该正文拆分段。"},
            {"at": "2026-12-04 15:40:00", "action": "发起签字请求",
             "detail": "签字请求 SIGN-2026-001 在途；冻结映射版本 r1（正文段+附件一迁移段）。"},
        ],
    }

    reviews: list[dict[str, Any]] = [
        {
            "review_id": SEED_REVIEW_ID,
            "sheet_id": SEED_SHEET_ID,
            "compare_no": "COMP-DIFF-2026-001",
            "contract_id": CONTRACT_ID,
            "status": "待确认",
            "segment_id": BODY_TARGET_ID,
            "channel": "正文",
            "version_label": "乙版",
            "opinion": SEED_OPINION,
            "conclusion": "",
            "assignee": "林复核",
            "snapshot": None,
            "created_at": "2026-12-04 15:38:00",
            "confirmed_at": None,
        }
    ]

    return {
        "contract": {
            "contract_id": CONTRACT_ID,
            "name": CONTRACT_NAME,
            "party_a": "恒泰制造有限公司",
            "party_b": "瑞丰供应有限公司",
            "reviewer": "林复核",
        },
        "map_revision": 1,
        "versions": [
            {"version_id": "V-A", "label": "甲版", "code": "甲", "status": "已归档",
             "created_at": "2026-11-18", "summary": "原始签署版：无条件赔偿位于正文第八条第1款。"},
            {"version_id": "V-B", "label": "乙版", "code": "乙", "status": "复核中",
             "created_at": "2026-11-28",
             "summary": "修订拆分：无条件赔偿原文移入附件一；正文第8.1条改为协商补充，第8.2条保留直接损失赔偿。"},
        ],
        "old_sentences": old_sentences,
        "segments": segments,
        "sheets": [sheet],
        "reviews": reviews,
        "events": [
            {"at": "2026-11-28 10:00:00", "kind": "revision", "title": "乙版修订完成",
             "detail": "甲版无条件赔偿移至乙版附件一（原文保留，高风险）；正文改为协商补充（中风险）。"},
            {"at": "2026-12-04 15:36:00", "kind": "sheet", "title": "旧差异定位单建立",
             "detail": "DL-2026-001 关联比对单 COMP-DIFF-2026-001，定位拆分后的赔偿条款。"},
            {"at": "2026-12-04 15:40:00", "kind": "signature", "title": "签字请求在途",
             "detail": "SIGN-2026-001 已发出，等待签字；此时迟到附件尚未到达。"},
        ],
    }


def segment_by_id(state: dict[str, Any], segment_id: str | None) -> dict[str, Any] | None:
    if not segment_id:
        return None
    return next((s for s in state["segments"] if s["segment_id"] == segment_id), None)


def arrived_segments(state: dict[str, Any]) -> list[dict[str, Any]]:
    return [s for s in state["segments"] if s.get("arrived", True)]


def group_links(state: dict[str, Any], old_id: str) -> list[dict[str, Any]]:
    return [s for s in arrived_segments(state) if s.get("derived_from") == old_id]


def mapping_groups(state: dict[str, Any]) -> list[dict[str, Any]]:
    """版本对照视图读模型：以甲版旧句为锚点，聚合正文/附件各新段的依据与等级。"""
    groups: list[dict[str, Any]] = []
    for old in state["old_sentences"]:
        links = group_links(state, old["old_id"])
        groups.append(
            {
                "old_sentence": old,
                "links": links,
                "body_links": [s for s in links if s["channel"] == "正文"],
                "attachment_links": [s for s in links if s["channel"] == "附件"],
                "levels": sorted({s["risk_level"] for s in links}),
                "link_count": len(links),
                "correspondence_basis": (
                    f"同一旧句 {old['old_id']}（{old['title']}）经移动/改写/补证后，"
                    f"对应正文 {sum(1 for s in links if s['channel'] == '正文')} 段、"
                    f"附件 {sum(1 for s in links if s['channel'] == '附件')} 段；"
                    "各新段分别保留本次风险等级，依据包括模型判定、关键词与法规。"
                ),
            }
        )
    return groups


def mapping_fingerprint(state: dict[str, Any]) -> str:
    """当前对应关系指纹：(旧句, 新段, 渠道, 等级, 原文) 的有序摘要。"""
    payload = [
        (s.get("derived_from"), s["segment_id"], s["channel"], s["risk_level"], s["text"])
        for s in sorted(arrived_segments(state), key=lambda x: x["segment_id"])
    ]
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def check_sheet(state: dict[str, Any], sheet: dict[str, Any]) -> list[dict[str, str]]:
    """对差异定位单做依据核对，返回问题列表；空列表表示核对通过。"""
    issues: list[dict[str, str]] = []
    target = segment_by_id(state, sheet.get("target_segment_id"))
    if target is None:
        issues.append(
            {
                "code": "TARGET_NOT_FOUND",
                "message": f"定位单适用段落 {sheet.get('target_segment_id')} 已不存在，无法核对。",
            }
        )
        return issues
    if sheet.get("target_channel") != "正文" or target["channel"] != "正文":
        issues.append(
            {
                "code": "TARGET_NOT_BODY",
                "message": "差异定位单的结论适用段必须是复核者选中的正文段，不能把原意见送到附件段落。",
            }
        )

    old_id = target["derived_from"]
    current_ids = {s["segment_id"] for s in group_links(state, old_id)}
    frozen_ids = set(sheet.get("frozen_links") or [])
    revision_changed = state.get("map_revision") != sheet.get("frozen_map_revision")
    if revision_changed or current_ids != frozen_ids:
        added = sorted(current_ids - frozen_ids)
        removed = sorted(frozen_ids - current_ids)
        added_desc = []
        for sid in added:
            seg = segment_by_id(state, sid)
            if seg:
                added_desc.append(f"{sid}（{seg['channel']}《{seg['title']}》/{seg['risk_level']}）")
        removed_desc = [f"{sid}" for sid in removed]
        message = (
            f"依据核对未通过：定位单 {sheet['sheet_id']} 签署冻结时，旧句 {old_id} 的对应段为 "
            f"{sorted(frozen_ids)}（映射版本 r{sheet.get('frozen_map_revision')}）；"
            f"当前映射版本 r{state.get('map_revision')}，对应段为 {sorted(current_ids)}。"
        )
        if added_desc:
            message += "迟到/新增对应段：" + "、".join(added_desc) + "。"
        if removed_desc:
            message += "消失对应段：" + "、".join(removed_desc) + "。"
        message += (
            f"正文所选段 {target['segment_id']}《{target['title']}》原文未变，仍是可继续办理的可用段落；"
            "请重开差异单并将原意见继续绑定该正文段后再签字确认。"
        )
        issues.append(
            {
                "code": "CORRESPONDENCE_CHANGED",
                "message": message,
                "added_segment_ids": ",".join(added),
                "removed_segment_ids": ",".join(removed),
                "frozen_map_revision": str(sheet.get("frozen_map_revision")),
                "current_map_revision": str(state.get("map_revision")),
            }
        )

    snapshot_text = (sheet.get("target_snapshot") or {}).get("text")
    if snapshot_text and snapshot_text != target["text"]:
        issues.append(
            {
                "code": "TARGET_TEXT_CHANGED",
                "message": f"所选正文段 {target['segment_id']} 原文与定位单冻结快照不一致，需重新定位。",
            }
        )
    return issues
