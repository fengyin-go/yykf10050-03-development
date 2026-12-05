# 合同审查台

本地NLP模型根据合同条款段落判断风险级别与缺失条款，展示判断依据并将模糊条款交给人工复核。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 合同登记 | `contract` | 合同 | 合同编号、合同名称、签约主体 |
| 条款抽取 | `clause` | 条款 | 条款编号、条款内容、条款分类 |
| 风险模型 | `risk_model` | 风险模型 | 模型版本、训练样本、准确率值 |
| 风险评估 | `risk_result` | 风险评估 | 评估编号、条款编号、风险等级 |
| 人工复核 | `review` | 人工复核 | 复核编号、原评估结果、复核意见 |
| 条款模板 | `template` | 条款模板 | 模板名称、条款分类、标准表述 |
| 缺失条款 | `gap` | 缺失条款 | 合同编号、缺失类型、影响程度 |
| 签约主体 | `party` | 签约主体 | 主体名称、信用等级、历史纠纷 |
| 期限管理 | `deadline` | 期限 | 期限编号、起算日期、截止日期 |
| 修订记录 | `amendment` | 修订记录 | 修订编号、修订内容、修订原因 |
| 关键词库 | `keyword` | 关键词 | 关键词、风险权重、匹配模式 |
| 训练样本 | `train_data` | 训练样本 | 样本编号、条款原文、标注结果 |
| 版本比对 | `compare` | 版本比对 | 比对编号、源版本号、目标版本 |
| 法规库 | `statute` | 法规 | 法规编号、法规名称、发布单位 |
| 纠错反馈 | `feedback` | 纠错 | 纠错编号、原预测项、正确结果 |
| 义务矩阵 | `obligation` | 义务矩阵 | 义务编号、责任主体、义务内容 |
| 违约金条款 | `penalty` | 违约金 | 条款编号、触发条件、计算方式 |
| 历史合同 | `history` | 历史合同 | 合同编号、合同摘要、履行状态 |
| 批量审核 | `batch` | 批量审核 | 批次编号、合同数量、审核进度 |
| 审核报告 | `report` | 审核报告 | 报告编号、合同编号、风险汇总 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 版本对照复核（修订条款依据对照）

版本比对模块在通用清单之外提供了独立的版本对照视图（前端 `/compare` 结果列表页 →
「版本对照 / 发起复核」或「打开版本对照视图」，视图路由 `/compare/version`），
后端由 `app/scenario.py`（甲/乙/丙版场景与对照/核对纯逻辑）、
`app/services/version_review.py`（差异定位单与分段复核用例）、
`app/routers/version_review.py`（`/api/version-review/*`）实现，
场景数据随 `app/seed.py` 写入 `version_review_state` 存储键。

业务主线与验收脚本一致：

1. 甲版旧句 `OLD-COMP-01`「无条件赔偿」在乙版拆分：原文整体移入附件一
   `SEG-B-ATT-01`（移动原文，保留高风险旧等级，可经
   `POST /segments/{id}/restore-original` 取回移动前原文）；正文第 8.1 条改写为
   「协商补充」`SEG-B-BODY-01`（新段，本次中风险）；正文第 8.2 条
   `SEG-B-BODY-02` 是另一段含「赔偿」的条款。
2. `GET /api/version-review/mapping` 以旧句为锚点聚合正文/附件各新段的
   对应依据（模型/关键词/法规/同源对照）与各自风险等级。
3. `POST /segments/{segment_id}/assign` 只改变被指派段的复核状态，
   同批其他正文段保持不动，并幂等镜像到通用 `review` 模块。
4. 旧差异定位单 `DL-2026-001` 绑定所选正文段 `SEG-B-BODY-01`，
   签字请求在途时 `POST /attachments/late-arrive` 补入迟到附件
   `SEG-B-ATT-LATE`（同一旧句的另一条高风险同级证据），映射版本 r1→r2；
   此后 `POST /sheets/{id}/sign` 经依据核对返回
   `ok:false, reason_code:"CORRESPONDENCE_CHANGED"` 与可读原因，单据置为「核对失败」。
5. `POST /sheets/{id}/reopen` 重开差异单：原意见与适用段仍锁定所选正文段
   （改指附件会被拒绝），冻结依据刷新到当前映射；再次 `sign` 成功，
   结论指明适用的拆分段落，并把乙版正文原文与旧等级冻结为复核快照。
6. `POST /versions/add-c` 新增丙版；`GET /reviews/{review_id}/lookback`
   只返回不可变的乙版冻结快照，丙版加入后回查内容不变。
7. `POST /api/version-review/reset` 可把场景恢复到甲→乙初始状态用于重放；
   完整脚本化验收见 `backend/tests/test_version_compare.py`（17 项测试全套通过）。
