<template>
  <section class="vc-page" data-testid="version-view">
    <header class="page-head vc-head">
      <div>
        <button class="link vc-back" data-testid="back-to-compare" type="button" @click="goBack">
          ← 返回版本比对结果列表
        </button>
        <h2>版本对照视图 · 修订条款依据对照</h2>
        <p class="page-desc">
          以甲版旧句为锚点，对照乙版<b>正文</b>与<b>附件</b>的对应依据并列出各自风险等级；
          通过差异定位单接手拆分后的条款，复核确认时指明结论适用的具体段落。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="reset-scenario" type="button" :disabled="busyKey === 'reset'" @click="doReset">
          重置演练场景
        </button>
      </div>
    </header>

    <p v-if="loadError" class="vc-alert error" role="alert" data-testid="view-load-error">{{ loadError }}</p>
    <p v-if="loading" class="vc-muted" role="status" data-testid="view-loading">正在载入版本对照数据…</p>

    <template v-if="state">
      <div v-if="notice" class="vc-alert" :class="notice.kind === 'ok' ? 'ok' : 'error'"
        role="status" data-testid="action-notice">
        {{ notice.text }}
      </div>

      <!-- 验收脚本进度 -->
      <ol class="vc-steps" data-testid="scenario-steps">
        <li v-for="step in steps" :key="step.key" class="vc-step" :class="{ done: step.done }"
          :data-testid="`step-${step.key}`" :data-done="String(step.done)">
          <span class="vc-step-mark">{{ step.done ? '✓' : '○' }}</span>
          <span class="vc-step-label">{{ step.label }}</span>
        </li>
      </ol>

      <!-- 合同与版本上下文 -->
      <div class="vc-context">
        <div class="vc-context-main">
          <strong>{{ state.contract.name }}</strong>
          <span class="vc-context-id">{{ state.contract.contract_id }}</span>
          <span class="vc-context-parties">{{ state.contract.party_a }} / {{ state.contract.party_b }}</span>
          <span class="vc-context-reviewer">复核人：{{ state.contract.reviewer }}</span>
        </div>
        <div class="vc-version-chips">
          <span v-for="v in state.versions" :key="v.version_id" class="vc-chip"
            :class="{ current: v.code === '乙' || v.code === '丙' }"
            :data-testid="`version-chip-${v.code}`">
            {{ v.label }} · {{ v.status }}
          </span>
          <span class="vc-revision" data-testid="map-revision">
            旧句对应关系版本 r{{ state.map_revision }}（指纹 {{ state.fingerprint }}）
          </span>
        </div>
      </div>

      <!-- 一、版本对照视图 -->
      <h3 class="vc-section-title">一、正文 / 附件 对应依据与风险等级（按同一旧句聚合）</h3>
      <div class="vc-groups">
        <article v-for="group in state.groups" :key="group.old_sentence.old_id" class="vc-group"
          :data-testid="`old-group-${group.old_sentence.old_id}`">
          <header class="vc-old-head">
            <div class="vc-old-meta">
              <span class="vc-old-id" data-testid="old-id">{{ group.old_sentence.old_id }}</span>
              <span class="vc-old-loc">{{ group.old_sentence.version_label }} · {{ group.old_sentence.container }}</span>
            </div>
            <span class="vc-badge" :class="riskClass(group.old_sentence.risk_level)"
              :data-testid="`old-level-${group.old_sentence.old_id}`">{{ group.old_sentence.risk_level }}（旧句）</span>
          </header>
          <blockquote class="vc-old-text" :data-testid="`old-text-${group.old_sentence.old_id}`">
            {{ group.old_sentence.text }}
          </blockquote>
          <ul class="vc-basis-list">
            <li v-for="(basis, i) in group.old_sentence.basis" :key="`old-b-${i}`">
              <span class="vc-basis-kind">{{ basis.kind }}</span>
              <span class="vc-basis-title">{{ basis.title }}</span>：{{ basis.detail }}
            </li>
          </ul>
          <p class="vc-correspondence" data-testid="correspondence-basis">
            🔗 {{ group.correspondence_basis }}
          </p>

          <div class="vc-links">
            <article v-for="seg in group.links" :key="seg.segment_id" class="vc-seg"
              :class="[seg.channel === '附件' ? 'is-attachment' : 'is-body',
                { selected: selectedTarget === seg.segment_id }]"
              :data-testid="`segment-${seg.segment_id}`"
              :data-channel="seg.channel"
              :data-risk="seg.risk_level"
              :data-review-state="seg.review_state"
              :data-selected="String(selectedTarget === seg.segment_id)">
              <div class="vc-seg-head">
                <span class="vc-channel" :class="seg.channel === '附件' ? 'ch-attach' : 'ch-body'"
                  :data-testid="`channel-${seg.segment_id}`">{{ seg.channel }}</span>
                <span class="vc-seg-title">{{ seg.title }}</span>
                <span class="vc-badge" :class="riskClass(seg.risk_level)"
                  :data-testid="`segment-level-${seg.segment_id}`">{{ seg.risk_level }}</span>
              </div>
              <div class="vc-seg-loc">{{ seg.container }}</div>
              <p class="vc-seg-text" :data-testid="`segment-text-${seg.segment_id}`">{{ seg.text }}</p>
              <div class="vc-lineage">
                <span class="vc-lineage-tag">{{ seg.lineage }}</span>
                {{ seg.lineage_note }}
                <span v-if="seg.same_level_as && seg.same_level_as.length" class="vc-same-level"
                  :data-testid="`same-level-${seg.segment_id}`">
                  与 {{ seg.same_level_as.join('、') }} 同为高风险证据
                </span>
              </div>
              <ul class="vc-basis-list compact">
                <li v-for="(basis, i) in seg.basis" :key="`seg-b-${i}`">
                  <span class="vc-basis-kind">{{ basis.kind }}</span>
                  <span class="vc-basis-title">{{ basis.title }}</span>：{{ basis.detail }}
                </li>
              </ul>
              <div class="vc-seg-status">
                复核状态：<b :data-testid="`segment-state-${seg.segment_id}`">{{ seg.review_state }}</b>
                <span v-if="seg.assignee"> · 负责人 {{ seg.assignee }}</span>
              </div>
              <div class="vc-seg-actions">
                <button class="btn small" type="button"
                  :data-testid="`select-target-${seg.segment_id}`"
                  :class="{ 'is-selected': selectedTarget === seg.segment_id }"
                  @click="selectTarget(seg)">
                  {{ selectedTarget === seg.segment_id ? '✓ 已选为适用段' : '选为定位单适用段' }}
                </button>
                <button v-if="seg.channel === '正文'" class="btn primary small" type="button"
                  :data-testid="`assign-${seg.segment_id}`"
                  :disabled="busyKey === `assign-${seg.segment_id}` || seg.review_state === '已确认'"
                  @click="doAssign(seg)">
                  {{ seg.review_state === '未指派' ? '指派复核' : seg.review_state === '已确认' ? '已复核确认' : '已指派（再次指派）' }}
                </button>
                <button v-if="seg.moved_from" class="btn small" type="button"
                  :data-testid="`restore-original-${seg.segment_id}`"
                  :disabled="busyKey === `restore-${seg.segment_id}`"
                  @click="doRestore(seg)">
                  {{ showOriginal[seg.segment_id] ? '收起移动前原文' : '查看移动前原文' }}
                </button>
              </div>
              <div v-if="showOriginal[seg.segment_id] && seg.moved_from" class="vc-original"
                :data-testid="`original-text-${seg.segment_id}`">
                <div class="vc-original-head">
                  移动前原文 · {{ seg.moved_from.version_label }} · {{ seg.moved_from.channel }} ·
                  {{ seg.moved_from.container }}
                </div>
                <blockquote>{{ seg.moved_from.text }}</blockquote>
              </div>
            </article>
          </div>
        </article>
      </div>

      <!-- 二、在途事件演练 -->
      <section class="vc-drill" data-testid="drill-panel">
        <h3 class="vc-section-title">二、在途事件演练：迟到附件与新增版本</h3>
        <p class="vc-muted">
          复核者已选中乙版正文 SEG-B-BODY-01，旧差异定位单的签字请求尚在途；
          补入迟到附件会为同一旧句增加另一条同级证据，改变旧句对应关系。
        </p>
        <div class="vc-drill-actions">
          <button class="btn primary" type="button" data-testid="late-attach-arrive"
            :disabled="lateArrived || busyKey === 'late'" @click="doLateArrive">
            {{ lateArrived ? `✓ 迟到附件已补入（映射 r${state.map_revision}）` : '补入迟到附件（另一条同级证据）' }}
          </button>
          <button class="btn" type="button" data-testid="add-version-c"
            :disabled="hasVersionC || busyKey === 'c'" @click="doAddC">
            {{ hasVersionC ? '✓ 丙版已新增' : '复核完成后新增丙版' }}
          </button>
        </div>
      </section>

      <!-- 三、差异定位单办理 -->
      <h3 class="vc-section-title">三、差异定位单办理（复核确认须指明拆分后段落）</h3>
      <section v-if="sheet" class="vc-sheet" :data-testid="`sheet-${sheet.sheet_id}`" :data-status="sheet.status">
        <header class="vc-sheet-head">
          <div>
            <div class="vc-sheet-title-line">
              <strong data-testid="sheet-no">{{ sheet.sheet_id }}</strong>
              <span class="vc-badge" :class="sheetStatusClass(sheet.status)" data-testid="sheet-status">{{ sheet.status }}</span>
            </div>
            <div class="vc-sheet-title">{{ sheet.title }}</div>
            <div class="vc-sheet-ref">
              来源比对单 {{ sheet.compare_no }}<span v-if="sheet.compare_id">（列表行 #{{ sheet.compare_id }}）</span>
              · {{ sheet.source_version }} → {{ sheet.target_version }} · 合同 {{ sheet.contract_id }}
            </div>
          </div>
          <div class="vc-sheet-target" data-testid="sheet-target">
            结论适用段：
            <b>{{ sheet.target_version }}·{{ sheet.target_channel }}</b>
            <span class="vc-seg-id">{{ sheet.target_segment_id }}</span>
            《{{ sheet.target_snapshot.title }}》
            <span class="vc-badge" :class="riskClass(sheet.target_snapshot.risk_level)">{{ sheet.target_snapshot.risk_level }}</span>
          </div>
        </header>

        <div class="vc-sheet-grid">
          <div class="vc-sheet-edit">
            <label class="vc-field-label" for="sheet-opinion">复核意见（始终绑定所选正文段，不会送到附件）</label>
            <textarea id="sheet-opinion" v-model="opinionDraft" class="vc-textarea" rows="7"
              data-testid="sheet-opinion" @input="opinionTouched = true"></textarea>
            <label class="vc-field-label" for="sheet-conclusion">结论适用说明（留空则使用系统生成的分段结论）</label>
            <input id="sheet-conclusion" v-model="conclusionDraft" class="vc-input"
              data-testid="sheet-conclusion" placeholder="例如：结论仅适用于乙版正文 SEG-B-BODY-01 第8.1条协商补充段" />
            <div class="vc-sheet-buttons">
              <button class="btn" type="button" data-testid="save-opinion"
                :disabled="busyKey === 'opinion'" @click="doSaveOpinion">保存意见</button>
              <button class="btn" type="button" data-testid="submit-signature"
                :disabled="busyKey === 'submit' || sheet.status === '已签字'" @click="doSubmitSignature">
                提交签字请求
              </button>
              <button class="btn" type="button" data-testid="check-sheet"
                :disabled="busyKey === 'check'" @click="doCheck">依据核对</button>
              <button class="btn primary" type="button" data-testid="sign-sheet"
                :disabled="busyKey === 'sign' || sheet.status === '已签字'" @click="doSign">
                {{ sheet.status === '核对失败' ? '重新签字 / 复核确认' : '签字 / 复核确认' }}
              </button>
              <button class="btn warn" type="button" data-testid="reopen-sheet"
                :disabled="busyKey === 'reopen' || sheet.status === '已签字'" @click="doReopen">
                重开差异单
              </button>
            </div>
          </div>

          <div class="vc-sheet-check">
            <div class="vc-freeze">
              <div>冻结映射版本：<b>r{{ sheet.frozen_map_revision }}</b> ｜ 当前映射版本：<b :class="{ stale: sheet.frozen_map_revision !== state.map_revision }">r{{ state.map_revision }}</b></div>
              <div class="vc-freeze-links">
                冻结对应段：
                <span v-for="id in sheet.frozen_links" :key="id" class="vc-link-chip"
                  :class="{ added: liveIssueAdded.includes(id) }" data-testid="frozen-link">{{ id }}</span>
              </div>
              <div v-if="sheet.signature_request" class="vc-sign-req"
                :data-testid="`signature-${sheet.signature_request.request_id}`">
                签字请求 {{ sheet.signature_request.request_id }}：
                <b :class="signatureStatusClass(sheet.signature_request.status)">{{ sheet.signature_request.status }}</b>
                <span class="vc-muted">（{{ sheet.signature_request.channel }}，{{ sheet.signature_request.created_at }}）</span>
              </div>
              <div v-else class="vc-muted">尚未发起签字请求。</div>
              <div v-if="sheet.reopen_count > 0" class="vc-reopen-count" data-testid="reopen-count">
                已重开 {{ sheet.reopen_count }} 次；原意见始终回到所选正文段。
              </div>
            </div>

            <div class="vc-check-result" :class="liveIssues.length ? 'fail' : 'pass'"
              data-testid="sheet-check-result" :data-passed="String(liveIssues.length === 0)">
              <template v-if="liveIssues.length">
                <strong>依据核对未通过，该单当前不能签字：</strong>
                <ul>
                  <li v-for="(issue, i) in liveIssues" :key="i" :data-testid="`check-issue-${issue.code}`">
                    <b>[{{ issue.code }}]</b> {{ issue.message }}
                  </li>
                </ul>
              </template>
              <template v-else>
                <strong>依据核对通过：</strong>定位单冻结的旧句对应关系与当前版本对照一致，
                所选正文段原文与等级可追溯，可以签字确认。
              </template>
            </div>

            <ul class="vc-sheet-history" data-testid="sheet-history">
              <li v-for="(item, i) in [...sheet.history].reverse()" :key="i">
                <span class="vc-history-at">{{ item.at }}</span>
                <b>{{ item.action }}</b>
                <p>{{ item.detail }}</p>
              </li>
            </ul>
          </div>
        </div>
      </section>

      <!-- 四、分段指派状态总览 -->
      <section class="vc-assign" data-testid="assignment-overview">
        <h3 class="vc-section-title">四、分段指派状态（仅被指派段流转，同批其他段保持不动）</h3>
        <div class="table-scroll">
          <table class="data-table vc-assign-table">
            <thead>
              <tr><th>段落编号</th><th>版本</th><th>渠道</th><th>段落标题</th><th>风险等级</th><th>复核状态</th><th>负责人</th></tr>
            </thead>
            <tbody>
              <tr v-for="seg in state.segments" :key="seg.segment_id"
                :data-testid="`assign-row-${seg.segment_id}`" :data-review-state="seg.review_state">
                <td>{{ seg.segment_id }}</td>
                <td>{{ seg.version_label }}</td>
                <td>{{ seg.channel }}{{ !seg.arrived ? '（未到达）' : '' }}</td>
                <td>{{ seg.title }}</td>
                <td><span class="vc-badge" :class="riskClass(seg.risk_level)">{{ seg.risk_level }}</span></td>
                <td data-testid="overview-state">{{ seg.review_state }}</td>
                <td>{{ seg.assignee || '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 五、旧复核回查 -->
      <section class="vc-lookback" data-testid="review-lookback">
        <h3 class="vc-section-title">五、旧复核回查（乙版原文与旧等级冻结快照）</h3>
        <div v-if="lookback && lookback.snapshot" class="vc-lookback-card"
          :data-testid="`lookback-${lookback.review_id}`">
          <div class="vc-lookback-head">
            <span class="vc-old-id">{{ lookback.review_id }}</span>
            <span class="vc-badge" :class="lookback.status === '已确认' ? 'risk-low' : 'risk-mid'">{{ lookback.status }}</span>
            <span class="vc-muted">确认时间 {{ lookback.confirmed_at }}</span>
            <span class="vc-immutable" data-testid="lookback-immutable">🔒 快照不可变，新增丙版不影响回查</span>
          </div>
          <div class="vc-lookback-scope" data-testid="lookback-scope">
            结论适用：{{ lookback.snapshot.version_label }}·{{ lookback.snapshot.channel }}
            段 <b>{{ lookback.snapshot.segment_id }}</b>《{{ lookback.snapshot.title }}》
            <span class="vc-badge" :class="riskClass(lookback.snapshot.risk_level)"
              data-testid="lookback-b-level">乙版旧等级：{{ lookback.snapshot.risk_level }}</span>
          </div>
          <blockquote class="vc-lookback-text" data-testid="lookback-b-text">{{ lookback.snapshot.text }}</blockquote>
          <div class="vc-lookback-opinion">
            <b>复核意见：</b>{{ lookback.opinion }}
          </div>
          <div class="vc-lookback-conclusion">
            <b>最终结论：</b>{{ lookback.conclusion }}
          </div>
        </div>
        <p v-else class="vc-muted" data-testid="lookback-empty">
          完成差异单签字确认后，此处展示该复核冻结的乙版正文原文与旧等级；此后新增丙版，回查仍保持乙版原貌。
        </p>
      </section>

      <!-- 六、事件留痕 -->
      <section class="vc-events">
        <h3 class="vc-section-title">六、事件与操作留痕</h3>
        <ul class="vc-event-log" data-testid="event-log">
          <li v-for="(event, i) in [...state.events].reverse()" :key="i">
            <span class="vc-history-at">{{ event.at }}</span>
            <b>{{ event.title }}</b>
            <p>{{ event.detail }}</p>
          </li>
        </ul>
      </section>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  addVersionC,
  arriveLateAttachment,
  assignSegment,
  checkSheet as apiCheckSheet,
  fetchLookback,
  fetchVrState,
  reopenSheet,
  resetVrScenario,
  restoreSegmentOriginal,
  saveSheetOpinion,
  signSheet,
  submitSheetSignature,
  type ActionEnvelope,
  type LookbackResult,
  type SheetCheckIssue,
  type VrSegment,
  type VrSheet,
  type VrState,
} from '@/api/version-review'

const BODY_TARGET_ID = 'SEG-B-BODY-01'
const LATE_SEGMENT_ID = 'SEG-B-ATT-LATE'

const route = useRoute()
const router = useRouter()

const state = ref<VrState | null>(null)
const loading = ref(true)
const loadError = ref('')
const notice = ref<{ kind: 'ok' | 'error'; text: string } | null>(null)
const busyKey = ref('')
const opinionDraft = ref('')
const conclusionDraft = ref('')
const opinionTouched = ref(false)
const showOriginal = ref<Record<string, boolean>>({})
const lookback = ref<LookbackResult | null>(null)
const activeSheetId = ref<string>((route.query.sheet as string) || 'DL-2026-001')
const selectedTarget = ref<string>(BODY_TARGET_ID)

const sheet = computed<VrSheet | null>(() => {
  if (!state.value) return null
  return state.value.sheets.find((item) => item.sheet_id === activeSheetId.value)
    ?? state.value.sheets[0]
    ?? null
})

const liveIssues = computed<SheetCheckIssue[]>(() => {
  if (!state.value || !sheet.value) return []
  return state.value.checks[sheet.value.sheet_id] ?? []
})

const liveIssueAdded = computed<string[]>(() =>
  liveIssues.value.flatMap((issue) => (issue.added_segment_ids ? issue.added_segment_ids.split(',') : [])),
)

const lateArrived = computed(() =>
  Boolean(state.value?.segments.find((seg) => seg.segment_id === LATE_SEGMENT_ID)?.arrived),
)
const hasVersionC = computed(() => Boolean(state.value?.versions.some((version) => version.code === '丙')))

const steps = computed(() => {
  const st = state.value
  if (!st) return []
  const target = st.segments.find((seg) => seg.segment_id === BODY_TARGET_ID)
  const otherBody = st.segments.find((seg) => seg.segment_id === 'SEG-B-BODY-02')
  const movedAtt = st.segments.find((seg) => seg.segment_id === 'SEG-B-ATT-01')
  const currentSheet = sheet.value
  const assignedBodyCount = st.segments.filter(
    (seg) => seg.version_id === 'V-B' && seg.channel === '正文' && seg.review_state !== '未指派',
  ).length
  const blockedBeforeReopen = Boolean(currentSheet?.checks.some((check) => !check.passed))
  return [
    {
      key: 'move-split',
      label: '甲版无条件赔偿移到附件、正文改为协商补充，分别查看两段新风险及其旧句',
      done: Boolean(target && movedAtt && target.text.includes('协商') && movedAtt.text.includes('无条件赔偿')),
    },
    {
      key: 'assign-one',
      label: '两段正文都含赔偿时仅指派其中一段复核，另一段状态保持不动',
      done: assignedBodyCount === 1 && otherBody?.review_state === '未指派',
    },
    {
      key: 'late-check',
      label: '用旧差异定位单确认乙版正文期间补入迟到附件，查看该单能否签字及原因',
      done: lateArrived.value && blockedBeforeReopen,
    },
    {
      key: 'reopen-confirm',
      label: '重开差异单后原意见回到所选正文，复核确认指明拆分后段落',
      done: currentSheet?.status === '已签字' && lookback.value?.snapshot?.segment_id === BODY_TARGET_ID,
    },
    {
      key: 'version-c-lookback',
      label: '完成确认后新增丙版，从旧复核回查仍看到乙版原文和旧等级',
      done: hasVersionC.value && lookback.value?.snapshot?.version_label === '乙版'
        && lookback.value?.snapshot?.risk_level === '中风险',
    },
  ]
})

function riskClass(level?: string): string {
  if (level === '高风险') return 'risk-high'
  if (level === '中风险') return 'risk-mid'
  if (level === '低风险') return 'risk-low'
  return 'risk-other'
}

function sheetStatusClass(status: string): string {
  if (status === '已签字') return 'risk-low'
  if (status === '核对失败') return 'risk-high'
  if (status === '待签字') return 'risk-mid'
  return 'risk-other'
}

function signatureStatusClass(status: string): string {
  if (status === '已签署') return 'sig-done'
  if (status.includes('失效')) return 'sig-dead'
  return 'sig-flight'
}

function goBack() {
  void router.push('/compare')
}

function selectTarget(seg: VrSegment) {
  selectedTarget.value = seg.segment_id
  notice.value = {
    kind: 'ok',
    text: `已选择 ${seg.version_label}${seg.channel}段 ${seg.segment_id}《${seg.title}》作为复核适用段；当前办理单仍为 ${sheet.value?.sheet_id ?? ''}。`,
  }
}

async function reload() {
  const data = await fetchVrState()
  state.value = data
  const current = data.sheets.find((item) => item.sheet_id === activeSheetId.value) ?? data.sheets[0]
  if (current) {
    activeSheetId.value = current.sheet_id
    selectedTarget.value = current.target_segment_id
    if (!opinionTouched.value) opinionDraft.value = current.opinion
    if (current.status === '已签字' && current.review_id) {
      try {
        const result = await fetchLookback(current.review_id)
        if (result.ok) lookback.value = result.lookback
      } catch {
        lookback.value = null
      }
    }
  }
}

async function runAction(key: string, action: () => Promise<ActionEnvelope>, after?: (res: ActionEnvelope) => void) {
  if (busyKey.value) return
  busyKey.value = key
  notice.value = null
  try {
    const result = await action()
    notice.value = { kind: result.ok ? 'ok' : 'error', text: result.message }
    await reload()
    after?.(result)
  } catch (error) {
    notice.value = { kind: 'error', text: error instanceof Error ? error.message : '操作失败' }
  } finally {
    busyKey.value = ''
  }
}

function doSaveOpinion() {
  if (!sheet.value) return
  void runAction('opinion', () => saveSheetOpinion(sheet.value!.sheet_id, opinionDraft.value), () => {
    opinionTouched.value = false
  })
}

function doSubmitSignature() {
  if (!sheet.value) return
  void runAction('submit', () => submitSheetSignature(sheet.value!.sheet_id))
}

function doCheck() {
  if (!sheet.value) return
  void runAction('check', () => apiCheckSheet(sheet.value!.sheet_id))
}

function doSign() {
  if (!sheet.value) return
  const id = sheet.value.sheet_id
  void runAction(
    'sign',
    () => signSheet(id, { opinion: opinionDraft.value, conclusion: conclusionDraft.value || undefined }),
    (result) => {
      if (result.ok && result.review) {
        lookback.value = result.review as LookbackResult
        opinionTouched.value = false
      }
    },
  )
}

function doReopen() {
  if (!sheet.value) return
  const id = sheet.value.sheet_id
  void runAction(
    'reopen',
    () => reopenSheet(id, { opinion: opinionDraft.value }),
    () => {
      opinionTouched.value = false
      conclusionDraft.value = ''
    },
  )
}

function doAssign(seg: VrSegment) {
  void runAction(`assign-${seg.segment_id}`, () =>
    assignSegment(seg.segment_id, { assignee: state.value?.contract.reviewer ?? '林复核' }))
}

async function doRestore(seg: VrSegment) {
  const opening = !showOriginal.value[seg.segment_id]
  showOriginal.value[seg.segment_id] = opening
  if (opening) {
    await runAction(`restore-${seg.segment_id}`, () => restoreSegmentOriginal(seg.segment_id))
  }
}

function doLateArrive() {
  void runAction('late', () => arriveLateAttachment())
}

function doAddC() {
  void runAction('c', () => addVersionC())
}

function doReset() {
  lookback.value = null
  conclusionDraft.value = ''
  opinionTouched.value = false
  showOriginal.value = {}
  void runAction('reset', async () => {
    const result = await resetVrScenario()
    opinionDraft.value = ''
    return result
  }, () => {
    activeSheetId.value = 'DL-2026-001'
    selectedTarget.value = BODY_TARGET_ID
  })
}

onMounted(async () => {
  try {
    await reload()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '版本对照数据读取失败'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.vc-page { max-width: 1320px; }
.vc-back { margin-bottom: 8px; font-size: 13px; }
.vc-head h2 { font-size: clamp(22px, 3vw, 30px); }
.vc-alert { border-radius: 8px; padding: 10px 14px; font-size: 13px; line-height: 1.6; margin: 10px 0; border: 1px solid; }
.vc-alert.ok { background: #eef8f0; border-color: #b7ddc2; color: #1d6b3a; }
.vc-alert.error { background: #fdf1f0; border-color: #f0c2bd; color: #b42318; }
.vc-muted { color: #50665e; font-size: 13px; line-height: 1.7; }

.vc-steps { list-style: none; margin: 14px 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 8px; }
.vc-step { display: flex; gap: 8px; align-items: flex-start; background: #fff; border: 1px solid #cfdbd5; border-radius: 8px; padding: 10px 12px; font-size: 12.5px; line-height: 1.6; color: #50665e; }
.vc-step.done { border-color: #7fc49a; background: #f1f9f3; color: #1d6b3a; }
.vc-step-mark { font-weight: 700; }
.vc-step.done .vc-step-mark { color: #16803c; }

.vc-context { background: #fff; border: 1px solid #cfdbd5; border-radius: 12px; padding: 14px 16px; margin: 12px 0 18px; display: flex; flex-direction: column; gap: 10px; }
.vc-context-main { display: flex; flex-wrap: wrap; gap: 10px; align-items: baseline; font-size: 14px; }
.vc-context-id { font-family: monospace; background: #e6ede7; border-radius: 4px; padding: 2px 8px; font-size: 12px; color: #344e40; }
.vc-context-parties, .vc-context-reviewer { color: #50665e; font-size: 12.5px; }
.vc-version-chips { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.vc-chip { border: 1px solid #cfdbd5; background: #f4f7f4; border-radius: 999px; padding: 4px 12px; font-size: 12.5px; color: #344e40; }
.vc-chip.current { background: #175849; border-color: #175849; color: #fff; font-weight: 600; }
.vc-revision { font-size: 12px; color: #50665e; font-family: monospace; }

.vc-section-title { font-size: 17px; margin: 22px 0 10px; color: #163e32; }
.vc-groups { display: flex; flex-direction: column; gap: 16px; }
.vc-group { background: #fff; border: 1px solid #cfdbd5; border-radius: 12px; padding: 16px; }
.vc-old-head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
.vc-old-meta { display: flex; flex-direction: column; gap: 4px; }
.vc-old-id { font-family: monospace; font-weight: 700; color: #175849; font-size: 13px; }
.vc-old-loc { font-size: 12.5px; color: #50665e; }
.vc-old-text { margin: 10px 0; padding: 12px 14px; background: #f6f8f6; border-left: 4px solid #708c70; border-radius: 0 8px 8px 0; font-size: 13.5px; line-height: 1.8; color: #192e27; }
.vc-basis-list { list-style: none; margin: 6px 0; padding: 0; display: flex; flex-direction: column; gap: 5px; }
.vc-basis-list li { font-size: 12.5px; line-height: 1.7; color: #3f574c; }
.vc-basis-kind { display: inline-block; background: #e6ede7; color: #344e40; border-radius: 4px; padding: 0 6px; font-size: 11px; margin-right: 6px; white-space: nowrap; }
.vc-basis-title { font-weight: 600; }
.vc-basis-list.compact { margin: 8px 0; }
.vc-correspondence { font-size: 12.5px; color: #175849; background: #eef6f0; border-radius: 6px; padding: 8px 10px; line-height: 1.7; margin: 8px 0; }

.vc-links { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 12px; margin-top: 10px; }
.vc-seg { border: 1px solid #cfdbd5; border-radius: 10px; padding: 12px 14px; display: flex; flex-direction: column; gap: 6px; background: #fdfefd; }
.vc-seg.is-body { border-top: 3px solid #1f6feb; }
.vc-seg.is-attachment { border-top: 3px solid #b07d2b; }
.vc-seg.selected { box-shadow: 0 0 0 2px #175849 inset; background: #f4faf6; }
.vc-seg-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.vc-channel { font-size: 11.5px; font-weight: 700; border-radius: 4px; padding: 2px 8px; color: #fff; }
.ch-body { background: #1f6feb; }
.ch-attach { background: #b07d2b; }
.vc-seg-title { font-weight: 700; font-size: 14px; color: #192e27; flex: 1; min-width: 120px; }
.vc-seg-loc { font-size: 12px; color: #50665e; }
.vc-seg-text { font-size: 13px; line-height: 1.8; margin: 2px 0; }
.vc-lineage { font-size: 12px; color: #50665e; line-height: 1.7; }
.vc-lineage-tag { display: inline-block; background: #eef2f7; color: #334155; border-radius: 4px; padding: 1px 7px; margin-right: 6px; font-weight: 600; }
.vc-same-level { display: inline-block; margin-left: 6px; color: #b42318; font-weight: 600; }
.vc-seg-status { font-size: 12.5px; color: #3f574c; }
.vc-seg-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.btn.small { min-height: 32px; padding: 4px 10px; font-size: 12.5px; }
.btn.is-selected { background: #e6f4ea; border-color: #7fc49a; color: #1d6b3a; font-weight: 600; }
.btn.warn { background: #fff7ed; border-color: #d9a05b; color: #9a5b12; }
.vc-original { margin-top: 8px; background: #fbf6ec; border: 1px dashed #d9a05b; border-radius: 8px; padding: 10px 12px; }
.vc-original-head { font-size: 12px; color: #8a5a17; font-weight: 600; margin-bottom: 6px; }
.vc-original blockquote { margin: 0; font-size: 13px; line-height: 1.8; color: #4a3413; }

.vc-badge { display: inline-block; border-radius: 999px; padding: 2px 10px; font-size: 12px; font-weight: 700; white-space: nowrap; }
.risk-high { background: #fde8e6; color: #b42318; border: 1px solid #f0c2bd; }
.risk-mid { background: #fdf3e0; color: #9a6700; border: 1px solid #ecd3a0; }
.risk-low { background: #e7f6ec; color: #16803c; border: 1px solid #b7ddc2; }
.risk-other { background: #eef2f7; color: #475569; border: 1px solid #d3dbe6; }

.vc-drill { background: #fff; border: 1px solid #cfdbd5; border-radius: 12px; padding: 14px 16px; margin: 18px 0; }
.vc-drill .vc-section-title { margin-top: 0; }
.vc-drill-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 10px; }

.vc-sheet { background: #fff; border: 1px solid #cfdbd5; border-radius: 12px; padding: 16px; margin-bottom: 18px; }
.vc-sheet[data-status='核对失败'] { border-color: #e0a39c; box-shadow: 0 0 0 1px #f0c2bd; }
.vc-sheet-head { display: flex; justify-content: space-between; gap: 14px; flex-wrap: wrap; border-bottom: 1px solid #e6ede7; padding-bottom: 12px; margin-bottom: 12px; }
.vc-sheet-title-line { display: flex; align-items: center; gap: 10px; }
.vc-sheet-title { font-size: 15px; font-weight: 700; margin: 6px 0 2px; }
.vc-sheet-ref { font-size: 12px; color: #50665e; }
.vc-sheet-target { font-size: 13px; background: #f4f7f4; border: 1px solid #cfdbd5; border-radius: 8px; padding: 10px 12px; max-width: 520px; line-height: 1.8; }
.vc-seg-id { font-family: monospace; color: #175849; font-weight: 700; margin: 0 4px; }
.vc-sheet-grid { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 18px; }
@media (max-width: 980px) { .vc-sheet-grid { grid-template-columns: 1fr; } }
.vc-field-label { display: block; font-size: 12.5px; color: #344e40; font-weight: 600; margin: 10px 0 4px; }
.vc-textarea, .vc-input { width: 100%; border: 1px solid #9eafa4; border-radius: 8px; padding: 9px 10px; font: inherit; font-size: 13px; line-height: 1.7; background: #fff; }
.vc-textarea { resize: vertical; }
.vc-sheet-buttons { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.vc-freeze { background: #f6f8f6; border-radius: 8px; padding: 10px 12px; font-size: 12.5px; line-height: 1.9; }
.vc-freeze .stale { color: #b42318; }
.vc-freeze-links { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
.vc-link-chip { font-family: monospace; font-size: 11px; background: #e6ede7; border-radius: 4px; padding: 1px 6px; color: #344e40; }
.vc-link-chip.added { background: #fde8e6; color: #b42318; border: 1px solid #f0c2bd; font-weight: 700; }
.vc-sign-req { margin-top: 6px; }
.sig-flight { color: #9a6700; }
.sig-done { color: #16803c; }
.sig-dead { color: #b42318; }
.vc-reopen-count { color: #9a5b12; font-weight: 600; }
.vc-check-result { border-radius: 8px; padding: 10px 12px; font-size: 12.5px; line-height: 1.7; margin: 10px 0; border: 1px solid; }
.vc-check-result.pass { background: #eef8f0; border-color: #b7ddc2; color: #1d6b3a; }
.vc-check-result.fail { background: #fdf1f0; border-color: #f0c2bd; color: #8a1c12; }
.vc-check-result ul { margin: 6px 0 0; padding-left: 18px; }
.vc-check-result li { margin-bottom: 6px; }
.vc-sheet-history { list-style: none; margin: 8px 0 0; padding: 0; max-height: 240px; overflow-y: auto; }
.vc-sheet-history li { border-bottom: 1px dashed #e0e7e2; padding: 6px 0; font-size: 12px; }
.vc-history-at { font-family: monospace; color: #7a8c83; margin-right: 8px; }
.vc-sheet-history p, .vc-event-log p { margin: 2px 0 0; color: #50665e; line-height: 1.6; }

.vc-assign { background: #fff; border: 1px solid #cfdbd5; border-radius: 12px; padding: 14px 16px; margin-bottom: 18px; }
.vc-assign .vc-section-title { margin-top: 0; }
.vc-assign-table td { font-size: 12.5px; }

.vc-lookback { background: #fff; border: 1px solid #cfdbd5; border-radius: 12px; padding: 16px; margin-bottom: 18px; }
.vc-lookback .vc-section-title { margin-top: 0; }
.vc-lookback-card { border: 1px solid #b7ddc2; background: #f7fcf8; border-radius: 10px; padding: 14px 16px; }
.vc-lookback-head { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.vc-immutable { margin-left: auto; font-size: 12px; color: #1d6b3a; font-weight: 600; }
.vc-lookback-scope { margin: 10px 0; font-size: 13.5px; line-height: 1.8; }
.vc-lookback-text { margin: 8px 0; padding: 12px 14px; background: #fff; border-left: 4px solid #16803c; border-radius: 0 8px 8px 0; font-size: 13.5px; line-height: 1.8; }
.vc-lookback-opinion, .vc-lookback-conclusion { font-size: 13px; line-height: 1.8; margin-top: 8px; }

.vc-events { background: #fff; border: 1px solid #cfdbd5; border-radius: 12px; padding: 14px 16px; }
.vc-events .vc-section-title { margin-top: 0; }
.vc-event-log { list-style: none; margin: 0; padding: 0; max-height: 320px; overflow-y: auto; }
.vc-event-log li { padding: 8px 0; border-bottom: 1px dashed #e0e7e2; font-size: 12.5px; }
</style>
