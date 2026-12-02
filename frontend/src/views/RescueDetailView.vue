<template>
  <section class="page">
    <header class="page-head">
      <div>
        <p class="crumb"><RouterLink to="/rescue_record">← 返回救护记录</RouterLink></p>
        <h2>救护记录 #{{ recordId }} · {{ record?.['救护对象'] || '读取中' }}</h2>
        <p class="page-desc">值班医生在此核实旧伤复发、提交再收治回执；实验班复核康复后，可继续办理新的放归。</p>
      </div>
      <div class="page-actions">
        <RouterLink class="btn" to="/transport">运输工作台</RouterLink>
        <button class="btn" data-testid="reload-detail" @click="load">刷新</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" data-testid="detail-error">{{ errorMessage }}</p>
    <p v-if="notice" class="notice-text" data-testid="detail-notice">{{ notice }}</p>

    <div v-if="record" class="detail-grid">
      <article class="panel">
        <h3>救护档案</h3>
        <dl class="kv">
          <template v-for="field in meta.fields" :key="field">
            <dt>{{ field }}</dt>
            <dd>{{ record[field] ?? '—' }}</dd>
          </template>
          <dt>当前状态</dt>
          <dd><span class="status-badge">{{ record.status }}</span></dd>
          <dt>收治类型</dt>
          <dd>{{ record['收治类型'] || '首次救护' }}</dd>
          <dt v-if="record['原救护记录ID']">原救护记录</dt>
          <dd v-if="record['原救护记录ID']">
            <RouterLink :to="`/rescue_record/${record['原救护记录ID']}`">#{{ record['原救护记录ID'] }}</RouterLink>
          </dd>
        </dl>
      </article>

      <article class="panel">
        <h3>本只动物的处置链</h3>
        <div v-if="!trace" class="muted">读取中…</div>
        <template v-else>
          <h4>放归处置</h4>
          <ul class="chain">
            <li v-for="release in trace.releases" :key="`r-${release.id}`" :class="{ dim: release.status === '已撤销' }">
              <RouterLink :to="`/release/${release.id}`">放归 #{{ release.id }}</RouterLink>
              <span class="chip">{{ release.status }}</span>
              <span class="muted">{{ release['放归去向'] }}</span>
              <span v-if="release['取消原因']" class="cancel">撤销：{{ release['取消原因'] }}</span>
            </li>
            <li v-if="!trace.releases.length" class="muted">暂无放归处置</li>
          </ul>
          <h4>再收治回执</h4>
          <ul class="chain">
            <li v-for="item in trace.readmits" :key="`m-${item.id}`">
              回执 #{{ item.id }} · {{ item['状态'] }} · 新症状：{{ item['新症状'] }}
              <span v-if="item['复核ID']" class="chip ok">复核 #{{ item['复核ID'] }}</span>
            </li>
            <li v-if="!trace.readmits.length" class="muted">暂无再收治回执</li>
          </ul>
          <h4>遗传样本（只读）</h4>
          <ul class="chain">
            <li v-for="sample in trace.genetic_samples" :key="`s-${sample.id}`">
              {{ sample['样本编号'] }} · 来源个体 {{ sample['来源个体'] }} · {{ sample.status }}
            </li>
            <li v-if="!trace.genetic_samples.length" class="muted">暂无样本</li>
          </ul>
        </template>
      </article>

      <article v-if="activeRelease" class="panel wide" data-testid="readmit-panel">
        <h3>再收治：核实旧伤复发</h3>
        <p class="hint">
          当前生效中的放归：<RouterLink :to="`/release/${activeRelease.id}`">#{{ activeRelease.id }}</RouterLink>
          （{{ activeRelease.status }}，去向 {{ activeRelease['放归去向'] }}）。
          提交后会生成独立再收治回执，同一事务内撤销该放归及运输交接。
        </p>
        <form class="flow-form" @submit.prevent="submitReadmit">
          <label>
            <span>受影响放归</span>
            <select v-model.number="readmitForm.release_id" data-testid="readmit-release">
              <option v-for="release in activeReleases" :key="release.id" :value="release.id">
                #{{ release.id }} · {{ release.status }} · {{ release['放归去向'] }}
              </option>
            </select>
          </label>
          <label class="grow">
            <span>新症状（新诊断）</span>
            <input v-model="readmitForm.symptoms" data-testid="readmit-symptoms" placeholder="例如：右后腿旧伤复发，跛行明显" />
          </label>
          <label>
            <span>值班医生</span>
            <input v-model="readmitForm.doctor" data-testid="readmit-doctor" />
          </label>
          <button class="btn primary" data-testid="submit-readmit" type="submit" :disabled="busy">
            {{ busy ? '提交中…' : '提交再收治回执' }}
          </button>
        </form>
      </article>

      <article v-if="readmitForThisRecord" class="panel wide" data-testid="readmit-receipt">
        <h3>再收治回执 #{{ readmitForThisRecord.id }}</h3>
        <dl class="kv">
          <dt>状态</dt><dd>{{ readmitForThisRecord['状态'] }}</dd>
          <dt>新症状</dt><dd>{{ readmitForThisRecord['新症状'] }}</dd>
          <dt>值班医生</dt><dd>{{ readmitForThisRecord['值班医生'] }}</dd>
          <dt>撤销原因</dt><dd>{{ readmitForThisRecord['撤销原因'] }}</dd>
          <dt>返站交接</dt>
          <dd><RouterLink :to="`/transport?handover=${readmitForThisRecord['交接ID']}`">交接 #{{ readmitForThisRecord['交接ID'] }}</RouterLink></dd>
          <dt>康复复核</dt>
          <dd v-if="readmitForThisRecord['复核ID']">#{{ readmitForThisRecord['复核ID'] }} · {{ recheckResult }}</dd>
          <dd v-else class="muted">尚未复核</dd>
        </dl>
        <div class="page-actions">
          <RouterLink v-if="readmitForThisRecord['状态'] === '已收治' && !readmitForThisRecord['复核ID']"
                      class="btn" :to="`/lab-recheck?sample=${sampleCode}`">
            实验班凭遗传样本复核康复
          </RouterLink>
          <span v-if="readmitForThisRecord['状态'] === '待返站接运'" class="hint">
            运输组尚未完成返站接运，站内收治后实验班才能复核。
          </span>
        </div>
      </article>

      <article v-if="canApplyRelease" class="panel wide" data-testid="apply-release-panel">
        <h3>依据本次复核申请新的放归</h3>
        <p class="hint">
          本次复核 <strong data-testid="applied-recheck">#{{ availableRecheck!.id }}</strong>
          （{{ availableRecheck!['复核结果'] }}，复核人 {{ availableRecheck!['复核人'] }}）指向本张再收治记录
          #{{ recordId }}。第一次准备的接领信息保存在旧放归中，不会被覆盖。
        </p>
        <form class="flow-form" @submit.prevent="submitRelease">
          <label class="grow">
            <span>放归去向</span>
            <input v-model="releaseForm.destination" data-testid="release-destination" />
          </label>
          <label>
            <span>原运输组</span>
            <input v-model="releaseForm.original_group" data-testid="release-group" />
          </label>
          <label>
            <span>站外交接点</span>
            <input v-model="releaseForm.handover_point" data-testid="release-point" />
          </label>
          <label>
            <span>申请医生</span>
            <input v-model="releaseForm.applicant" data-testid="release-applicant" />
          </label>
          <button class="btn primary" data-testid="submit-release" type="submit" :disabled="busy">
            {{ busy ? '提交中…' : '提交新的放归申请' }}
          </button>
        </form>
        <p v-if="createdRelease" class="notice-text">
          新放归 #{{ createdRelease.id }} 已提交，使用复核 #{{ createdRelease['复核ID'] }}。
          <RouterLink :to="`/release/${createdRelease.id}`">查看放归详情</RouterLink>
        </p>
      </article>

      <article v-if="showLegacyBlocked" class="panel wide blocked" data-testid="legacy-blocked">
        <h3>旧康复记录不能直接再放归</h3>
        <p>
          本只动物经历过再收治。系统不接受用以前的“完全康复”记录再次确认放归；
          请由实验班完成本次复核，并基于新的再收治记录提交放归申请。
        </p>
      </article>
    </div>

    <div v-else-if="!errorMessage" class="muted">正在读取救护档案…</div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { getAnimalTrace } from '@/api/rescue-flow'
import type { AnimalTrace, FlowRecord } from '@/api/rescue-flow'
import { moduleMeta } from '@/data/modules'
import { request } from '@/api/client'

const props = defineProps<{ moduleKey?: string; id?: string }>()
const route = useRoute()
const recordId = computed(() => Number(props.id ?? route.params.id))
const meta = moduleMeta('rescue_record')

const record = ref<FlowRecord | null>(null)
const trace = ref<AnimalTrace | null>(null)
const errorMessage = ref('')
const notice = ref('')
const busy = ref(false)
const createdRelease = ref<FlowRecord | null>(null)
const createdRecheck = ref<FlowRecord | null>(null)

const readmitForm = reactive({ release_id: 0, symptoms: '', doctor: '' })
const releaseForm = reactive({
  destination: '',
  original_group: '可可西里运输一组',
  handover_point: '卓乃湖站外固定交接点',
  applicant: '',
})

const activeStatuses = new Set(['待放归', '待接领', '运输交接中', '已放归'])
const activeReleases = computed(() =>
  (trace.value?.releases || []).filter((row) => activeStatuses.has(String(row.status))),
)
const activeRelease = computed(() => activeReleases.value[0] || null)

const readmitForThisRecord = computed(() => {
  if (!trace.value) return null
  return (
    trace.value.readmits.find(
      (item) => Number(item['再收治记录ID']) === recordId.value,
    ) || null
  )
})

const recheckResult = computed(() => {
  const id = readmitForThisRecord.value?.['复核ID']
  return trace.value?.rechecks.find((row) => row.id === id)?.['复核结果'] || ''
})

const availableRecheck = computed(() => {
  if (!trace.value || !readmitForThisRecord.value) return null
  if (readmitForThisRecord.value['状态'] !== '复核康复') return null
  return (
    trace.value.rechecks.find(
      (row) => row.id === readmitForThisRecord.value!['复核ID'],
    ) || null
  )
})

const canApplyRelease = computed(
  () => !!availableRecheck.value && !activeRelease.value && !createdRelease.value,
)

const showLegacyBlocked = computed(
  () => !!trace.value?.readmits.length && !readmitForThisRecord.value,
)

const sampleCode = computed(() => trace.value?.genetic_samples[0]?.['样本编号'] || '')

async function load() {
  errorMessage.value = ''
  try {
    const detail = await request(`/api/rescue_record/${recordId.value}`)
    if (!detail.ok) throw new Error(`救护记录 #${recordId.value} 读取失败`)
    record.value = (await detail.json()) as FlowRecord
    const animal = String(record.value['救护对象'] || '')
    if (animal) {
      trace.value = await getAnimalTrace(animal)
      if (activeRelease.value && !readmitForm.release_id) {
        readmitForm.release_id = activeRelease.value.id
      }
      readmitForm.doctor ||= String(record.value['救护人'] || '')
      releaseForm.destination ||= String(activeRelease.value?.['放归去向'] || record.value['发现地点'] || '')
      releaseForm.applicant ||= String(record.value['救护人'] || '')
    }
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '救护详情读取失败'
  }
}

async function submitReadmit() {
  busy.value = true
  errorMessage.value = ''
  notice.value = ''
  try {
    const response = await request('/api/rescue-flow/readmits', {
      method: 'POST',
      body: JSON.stringify({
        rescue_record_id: recordId.value,
        release_id: readmitForm.release_id,
        symptoms: readmitForm.symptoms,
        doctor: readmitForm.doctor,
      }),
    })
    const result = await response.json()
    if (!result.ok) throw new Error(result.message)
    notice.value = result.message
    await load()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '再收治提交失败'
  } finally {
    busy.value = false
  }
}

async function submitRelease() {
  busy.value = true
  errorMessage.value = ''
  notice.value = ''
  try {
    const response = await request('/api/rescue-flow/releases', {
      method: 'POST',
      body: JSON.stringify({
        rescue_record_id: recordId.value,
        recheck_id: availableRecheck.value?.id,
        destination: releaseForm.destination,
        original_group: releaseForm.original_group,
        handover_point: releaseForm.handover_point,
        applicant: releaseForm.applicant,
      }),
    })
    const result = await response.json()
    if (!result.ok) throw new Error(result.message)
    createdRelease.value = result.data.release
    notice.value = result.message
    await load()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '放归申请提交失败'
  } finally {
    busy.value = false
  }
}

onMounted(load)
watch(recordId, load)
</script>

<style scoped>
.crumb { font-size: 12px; margin: 0 0 6px; }
.crumb a { color: #1f6feb; text-decoration: none; }
.detail-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); gap: 14px; }
.panel { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
.panel.wide { grid-column: 1 / -1; }
.panel h3 { margin: 0 0 10px; font-size: 16px; }
.panel h4 { margin: 14px 0 6px; font-size: 13px; color: #344e40; }
.kv { display: grid; grid-template-columns: 96px 1fr; gap: 6px 10px; margin: 0; font-size: 13px; }
.kv dt { color: var(--muted); }
.kv dd { margin: 0; }
.chain { list-style: none; padding: 0; margin: 0; font-size: 13px; display: grid; gap: 6px; }
.chain li { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.chain li.dim { opacity: 0.6; }
.chain a { color: #1f6feb; }
.chip { background: #e6ede7; border-radius: 10px; padding: 1px 8px; font-size: 11px; }
.chip.ok { background: #dcfce7; color: #166534; }
.cancel { color: #b42318; font-size: 12px; flex-basis: 100%; }
.status-badge { background: #eef2f7; border-radius: 10px; padding: 2px 8px; font-size: 12px; }
.muted { color: var(--muted); }
.hint { color: var(--muted); font-size: 13px; line-height: 1.6; }
.flow-form { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; margin-top: 10px; }
.flow-form label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
.flow-form label.grow { flex: 1 1 220px; }
.flow-form input, .flow-form select { padding: 8px; border: 1px solid #9eafa4; border-radius: 6px; font: inherit; }
.notice-text { color: #166534; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 8px 12px; font-size: 13px; }
.blocked { border-color: #fecaca; background: #fff5f5; }
</style>
