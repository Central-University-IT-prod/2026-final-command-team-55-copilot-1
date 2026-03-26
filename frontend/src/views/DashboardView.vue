<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useLocale } from '@/composables/useLocale'
import { useAuth } from '@/composables/useAuth'
import ResultRenderer from '@/components/results/ResultRenderer.vue'
import type { QueryResult } from '@/types'

const { t } = useLocale()
const { getAuthHeaders } = useAuth()
const router = useRouter()

// ── Types ──

interface ScenarioWidget {
  id: number
  query: string
  status: string
  result_type: string
  created_at: string
  result: QueryResult | null
  steps_count: number
  steps_completed: number
}

// ── State ──

const isLoading = ref(true)
const error = ref<string | null>(null)
const widgets = ref<ScenarioWidget[]>([])
const expandedWidget = ref<number | null>(null)

// ── Fetch scenario results to build dashboard ──

async function fetchDashboard() {
  isLoading.value = true
  error.value = null
  try {
    const headers = getAuthHeaders()

    // Get scenarios with their steps
    const resp = await fetch('/api/v1/scenarios?limit=20', { headers })
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
    const scenarios = await resp.json()

    // For each completed scenario, fetch its steps in parallel
    const relevantScenarios = scenarios.filter(
      (s: any) => s.status === 'completed' || s.status === 'error'
    )

    const stepsResults = await Promise.all(
      relevantScenarios.map((s: any) =>
        fetch(`/api/v1/scenarios/${s.id}/steps`, { headers })
          .then(r => r.ok ? r.json() : [])
          .catch(() => [])
      )
    )

    const built: ScenarioWidget[] = relevantScenarios.map((s: any, i: number) => {
      const steps = stepsResults[i]
      let result: QueryResult | null = null
      let resultType = s.summary?.result_type || 'text'

      // Find the last format_output step with data
      const formatSteps = steps.filter((st: any) => st.action === 'format_output' && st.response_data)
      if (formatSteps.length > 0) {
        const last = formatSteps[formatSteps.length - 1]
        const data = last.response_data
        if (data?.output_type && data?.data) {
          result = { type: data.output_type, data: data.data }
          resultType = data.output_type
        }
      }

      return {
        id: s.id,
        query: s.query,
        status: s.status,
        result_type: resultType,
        created_at: s.created_at,
        result,
        steps_count: s.summary?.total_steps || 0,
        steps_completed: s.summary?.completed || 0,
      }
    })

    widgets.value = built
  } catch (e: any) {
    error.value = e.message || 'Failed to load'
  } finally {
    isLoading.value = false
  }
}

onMounted(fetchDashboard)

const hasWidgets = computed(() => widgets.value.length > 0)

function toggleExpand(id: number) {
  expandedWidget.value = expandedWidget.value === id ? null : id
}

function goToChat() {
  router.push('/chat')
}

function goToScenario(id: number) {
  router.push('/scenarios')
}

function formatTime(d: string) {
  const date = new Date(d)
  const now = new Date()
  const diff = now.getTime() - date.getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(diff / 3600000)
  if (hrs < 24) return `${hrs}h ago`
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

const typeIcon: Record<string, string> = {
  table: 'pi-table',
  chart: 'pi-chart-bar',
  text: 'pi-align-left',
  list: 'pi-list',
  map: 'pi-map',
  image: 'pi-image',
  dashboard: 'pi-th-large',
}

const typeLabel: Record<string, string> = {
  table: 'Table',
  chart: 'Chart',
  text: 'Text',
  list: 'List',
  map: 'Map',
  image: 'Image',
  dashboard: 'Multi-panel',
}
</script>

<template>
  <div class="dashboard-view">
    <div class="dashboard-container">

      <!-- Header -->
      <div class="dash-header">
        <div>
          <h1 class="dash-title">{{ t('nav.dashboard') }}</h1>
          <p class="dash-subtitle">Auto-generated from executed scenarios</p>
        </div>
        <button class="refresh-btn" @click="fetchDashboard" :disabled="isLoading" title="Refresh">
          <i class="pi pi-refresh" :class="{ 'pi-spin': isLoading }"></i>
        </button>
      </div>

      <!-- Loading -->
      <div v-if="isLoading" class="dash-loading">
        <div class="widget-grid">
          <div v-for="i in 4" :key="i" class="widget-skeleton">
            <div class="skeleton" style="width:60%;height:14px;margin-bottom:10px"></div>
            <div class="skeleton" style="width:100%;height:120px;border-radius:8px"></div>
          </div>
        </div>
      </div>

      <!-- Error -->
      <div v-else-if="error" class="dash-empty">
        <i class="pi pi-exclamation-triangle" style="font-size:40px;color:var(--color-error)"></i>
        <p>{{ error }}</p>
        <button class="action-btn" @click="fetchDashboard">Retry</button>
      </div>

      <!-- Empty -->
      <div v-else-if="!hasWidgets" class="dash-empty">
        <i class="pi pi-th-large empty-icon"></i>
        <h2>No scenarios yet</h2>
        <p>Run queries in Chat to generate dashboard widgets automatically.</p>
        <button class="action-btn" @click="goToChat">Go to Chat</button>
      </div>

      <!-- Widgets -->
      <template v-else>
        <p class="widget-count">{{ widgets.length }} scenario{{ widgets.length !== 1 ? 's' : '' }} executed</p>

        <div class="widget-grid">
          <div
            v-for="w in widgets"
            :key="w.id"
            class="widget-card"
            :class="{ expanded: expandedWidget === w.id, 'has-result': !!w.result }"
          >
            <!-- Widget header -->
            <div class="widget-header" @click="toggleExpand(w.id)">
              <div class="widget-type-icon">
                <i class="pi" :class="typeIcon[w.result_type] || 'pi-file'"></i>
              </div>
              <div class="widget-info">
                <div class="widget-query">{{ w.query }}</div>
                <div class="widget-meta">
                  <span class="widget-type-label">{{ typeLabel[w.result_type] || w.result_type }}</span>
                  <span class="meta-sep">&middot;</span>
                  <span>{{ w.steps_completed }}/{{ w.steps_count }} steps</span>
                  <span class="meta-sep">&middot;</span>
                  <span>{{ formatTime(w.created_at) }}</span>
                </div>
              </div>
              <div class="widget-actions">
                <button class="icon-btn" @click.stop="goToScenario(w.id)" title="View scenario">
                  <i class="pi pi-share-alt"></i>
                </button>
                <i class="pi expand-chevron" :class="expandedWidget === w.id ? 'pi-chevron-up' : 'pi-chevron-down'"></i>
              </div>
            </div>

            <!-- Widget result (expanded) -->
            <div v-if="expandedWidget === w.id && w.result" class="widget-result">
              <ResultRenderer :result="w.result" />
            </div>
            <div v-else-if="expandedWidget === w.id && !w.result" class="widget-no-result">
              <i class="pi pi-info-circle"></i>
              <span>No visual result stored for this scenario.</span>
            </div>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.dashboard-view {
  flex: 1;
  overflow-y: auto;
  padding: 24px 32px;
  background: var(--color-bg-secondary, #f8f9fa);
}

.dashboard-container {
  max-width: 1000px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.dash-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.dash-title {
  font-size: 24px;
  font-weight: 700;
  color: var(--color-text-primary);
  margin: 0;
}

.dash-subtitle {
  font-size: 13px;
  color: var(--color-text-tertiary);
  margin: 4px 0 0;
}

.refresh-btn {
  width: 36px;
  height: 36px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: var(--color-bg);
  color: var(--color-text-secondary);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.refresh-btn:hover { background: var(--color-bg-tertiary); }
.refresh-btn:disabled { opacity: 0.5; }

.widget-count {
  font-size: 13px;
  color: var(--color-text-tertiary);
  margin: 0;
}

/* ── Widget grid ── */
.widget-grid {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.widget-card {
  background: var(--color-bg);
  border: 1px solid var(--color-border-light);
  border-radius: 12px;
  overflow: hidden;
  transition: box-shadow 0.15s;
}

.widget-card:hover {
  box-shadow: 0 2px 8px rgba(0,0,0,0.06);
}

.widget-card.expanded {
  box-shadow: 0 4px 16px rgba(0,0,0,0.08);
}

/* ── Widget header ── */
.widget-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  cursor: pointer;
  transition: background 0.1s;
}

.widget-header:hover {
  background: var(--color-bg-secondary);
}

.widget-type-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: var(--color-accent-light);
  color: var(--color-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  flex-shrink: 0;
}

.widget-info {
  flex: 1;
  min-width: 0;
}

.widget-query {
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.widget-meta {
  font-size: 12px;
  color: var(--color-text-tertiary);
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 2px;
}

.widget-type-label {
  font-weight: 500;
  color: var(--color-accent);
}

.meta-sep {
  color: var(--color-border);
}

.widget-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.icon-btn {
  width: 28px;
  height: 28px;
  border: none;
  background: transparent;
  border-radius: 6px;
  color: var(--color-text-tertiary);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.icon-btn:hover {
  background: var(--color-bg-tertiary);
  color: var(--color-accent);
}

.expand-chevron {
  font-size: 12px;
  color: var(--color-text-tertiary);
  transition: transform 0.2s;
}

/* ── Widget result ── */
.widget-result {
  border-top: 1px solid var(--color-border-light);
  padding: 0;
}

.widget-no-result {
  border-top: 1px solid var(--color-border-light);
  padding: 20px;
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--color-text-tertiary);
  font-size: 13px;
}

/* ── Empty / loading ── */
.dash-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 60px 20px;
  text-align: center;
}

.dash-empty .empty-icon { font-size: 48px; color: var(--color-border); }
.dash-empty h2 { font-size: 20px; color: var(--color-text-primary); margin: 0; }
.dash-empty p { font-size: 14px; color: var(--color-text-secondary); margin: 0; max-width: 400px; }

.action-btn {
  padding: 10px 24px;
  background: var(--color-accent);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  margin-top: 4px;
}

.action-btn:hover { opacity: 0.9; }

.dash-loading { padding: 20px 0; }

.widget-skeleton {
  background: var(--color-bg);
  border: 1px solid var(--color-border-light);
  border-radius: 12px;
  padding: 16px;
}

.skeleton {
  background: linear-gradient(90deg, var(--color-bg-secondary) 25%, var(--color-border-light) 50%, var(--color-bg-secondary) 75%);
  background-size: 200% 100%;
  animation: shimmer 1.5s infinite;
  border-radius: 4px;
}

@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* ── Responsive ── */
@media (max-width: 768px) {
  .dashboard-view { padding: 16px; }
  .widget-header { padding: 12px; gap: 10px; }
  .widget-type-icon { width: 32px; height: 32px; font-size: 14px; }
  .widget-query { font-size: 13px; }
}

@media (max-width: 480px) {
  .dashboard-view { padding: 12px; }
  .dash-title { font-size: 20px; }
  .widget-meta { flex-wrap: wrap; }
}
</style>
