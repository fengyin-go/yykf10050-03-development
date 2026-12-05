<template>
  <section class="page compare-page" data-module="compare" data-testid="compare-workbench">
    <header class="page-head">
      <div>
        <h2>版本比对</h2>
        <p class="page-desc">
          法务在版本比对中核对比对编号与源版本号；可从比对结果列表直接打开
          <b>版本对照视图</b>，核对正文与附件的修订条款依据、各自风险等级并发起分段复核。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-version-view" type="button" @click="openVersionView()">
          打开版本对照视图
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">导出版本比对清单</button>
      </div>
    </header>

    <div class="vc-entry-banner" data-testid="version-view-entry">
      <div class="vc-entry-text">
        <strong>修订条款依据对照 · 甲版 → 乙版赔偿条款拆分</strong>
        <span>
          甲版「无条件赔偿」已移至乙版附件一（高风险原文保留），乙版正文第 8.1 条改为「协商补充」（中风险）；
          同一旧句对应正文与附件多段依据，迟到附件会改变旧句对应关系并触发差异单核对。
        </span>
      </div>
      <button class="btn primary" data-testid="open-scenario-sheet" type="button"
        @click="openVersionView('DL-2026-001')">
        从差异定位单 DL-2026-001 发起复核
      </button>
    </div>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label class="filter-item">
        <span>比对编号</span>
        <input v-model="keyword" data-testid="filter-比对编号" placeholder="按比对编号检索" />
      </label>
      <label class="filter-item">
        <span>当前状态</span>
        <select v-model="statusFilter" data-testid="filter-status">
          <option value="">全部状态</option>
          <option v-for="status in meta.statuses" :key="status" :value="status">{{ status }}</option>
        </select>
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr>
            <th v-for="column in meta.fields" :key="column">{{ column }}</th>
            <th>当前状态</th>
            <th>可执行动作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
            <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
            <td>{{ row.status }}</td>
            <td class="row-actions">
              <button class="link vc-view-link" type="button"
                :data-testid="`open-version-view-${row.id}`"
                @click="openVersionView(String(row.sheet_id || ''), Number(row.id))">
                版本对照 / 发起复核
              </button>
              <button
                v-for="action in meta.actions"
                :key="action"
                class="link"
                type="button"
                :data-testid="`action-${row.id}-${action}`"
                @click="runAction(action, row)"
              >
                {{ action }}
              </button>
            </td>
          </tr>
          <tr v-if="!rows.length">
            <td :colspan="meta.fields.length + 2" class="empty-state">暂无版本比对数据</td>
          </tr>
        </tbody>
      </table>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条版本比对记录</span>
      <span v-if="errorMessage" class="error-text" data-testid="compare-error">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  downloadEntries,
  listEntries,
  moduleMeta,
  runAction as applyAction,
} from '@/api/backend-service'
import type { EntryRow } from '@/data/types'

const router = useRouter()
const meta = moduleMeta('compare')
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const keyword = ref('')
const statusFilter = ref('')

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === '已确认').length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function openVersionView(sheetId?: string, compareId?: number) {
  const query: Record<string, string> = {}
  if (sheetId) query.sheet = sheetId
  if (compareId) query.compareId = String(compareId)
  void router.push({ path: '/compare/version', query })
}

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    const filters: Record<string, string> = {}
    if (keyword.value) filters[meta.fields[0]] = keyword.value
    if (statusFilter.value) filters.status = statusFilter.value
    await downloadEntries(meta.key, filters)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const filters: Record<string, string> = {}
    if (keyword.value.trim()) filters[meta.fields[0]] = keyword.value.trim()
    if (statusFilter.value) filters.status = statusFilter.value
    const payload = await listEntries(meta.key, filters)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) {
      errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
    }
  }
}

onMounted(reload)
</script>

<style scoped>
.vc-entry-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  background: linear-gradient(120deg, #eef6f0, #f7fbf4);
  border: 1px solid #b9d4c2;
  border-radius: 12px;
  padding: 16px 18px;
  margin: 14px 0;
}
.vc-entry-text {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-width: 820px;
  font-size: 13px;
  line-height: 1.7;
  color: #344e40;
}
.vc-entry-text strong {
  font-size: 15px;
  color: #163e32;
}
.vc-view-link {
  font-weight: 600;
  white-space: nowrap;
}
.filter-item select {
  min-height: 38px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 6px 10px;
  font: inherit;
  background: #fff;
}
</style>
