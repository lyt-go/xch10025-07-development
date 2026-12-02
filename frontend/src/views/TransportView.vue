<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>运输工作台</h2>
        <p class="page-desc">查看站外交接、确认返站接运组、办理动物交接与到站；站内接收凭实际返站组的运送凭据收治。</p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="transport-refresh" @click="loadList">刷新</button>
      </div>
    </header>

    <p v-if="listError" class="error-text">{{ listError }}</p>

    <div class="transport-layout">
      <aside class="panel handover-list">
        <h3>运输交接单</h3>
        <ul>
          <li v-for="item in handovers" :key="item.id">
            <button
              class="handover-item"
              :class="{ active: item.id === selectedId }"
              :data-testid="`handover-${item.id}`"
              @click="selectHandover(item.id)"
            >
              <span class="handover-title">交接 #{{ item.id }} · {{ item['救护对象'] }}</span>
              <span class="chip">{{ item.status }}</span>
              <span class="muted small">{{ item['交接点'] }}</span>
            </button>
          </li>
          <li v-if="!handovers.length" class="muted">暂无运输交接</li>
        </ul>
      </aside>

      <div v-if="detail" class="detail-column">
        <article class="panel">
          <h3>交接 #{{ detail.handover.id }} · {{ detail.handover['救护对象'] }}</h3>
          <dl class="kv">
            <dt>交接状态</dt><dd data-testid="handover-status">{{ detail.handover.status }}</dd>
            <dt>交接点</dt><dd>{{ detail.handover['交接点'] }}</dd>
            <dt>原运输组</dt><dd>{{ detail.handover['原运输组'] }}</dd>
            <dt>站内运输组</dt><dd>{{ detail.handover['站内运输组'] }}</dd>
            <dt>当前持有组</dt><dd data-testid="custody-group">{{ detail.custody_group || '—' }}</dd>
            <dt>返站组</dt>
            <dd data-testid="return-group">{{ detail.current_group || '未确认' }}</dd>
            <dt>放归处置</dt>
            <dd>
              <RouterLink v-if="detail.release" :to="`/release/${detail.release.id}`">
                #{{ detail.release.id }} · {{ detail.release.status }}
              </RouterLink>
            </dd>
          </dl>
          <p v-if="detail.cancel_reason" class="cancel-banner" data-testid="cancel-reason">
            原放归已撤销：{{ detail.cancel_reason }}
          </p>
          <p class="hint">
            可返站接运资格：{{ detail.eligible_groups.join(' / ') }}。
            {{ detail.current_group ? `当前只有「${detail.current_group}」可以把动物带回救护站。` : '两组均可提交接运确认，以先受理的一组为准。' }}
          </p>
          <div class="page-actions">
            <button class="btn danger" data-testid="release-delivery" :disabled="busy" @click="attemptReleaseDelivery">
              按原去向送往放归点
            </button>
            <span v-if="deliveryMessage" class="error-text small" data-testid="delivery-message">{{ deliveryMessage }}</span>
          </div>
        </article>

        <article class="panel">
          <h3>接运确认（两组可同时提交）</h3>
          <form class="flow-form" @submit.prevent="submitPickup">
            <label>
              <span>接运组</span>
              <select v-model="pickupGroup" data-testid="pickup-group">
                <option v-for="group in detail.eligible_groups" :key="group" :value="group">{{ group }}</option>
              </select>
            </label>
            <button class="btn primary" data-testid="submit-pickup" type="submit" :disabled="busy">确认接运</button>
            <button class="btn" data-testid="query-pickup" type="button" :disabled="busy" @click="queryPickup">
              查询请求是否已受理
            </button>
          </form>
          <p class="hint">
            本组请求号：<code data-testid="pickup-request-id">{{ currentRequestId || '—' }}</code>。
            请求发出后若响应中断，重新打开同一交接会沿用该请求号重试，服务端返回第一次的办理结果。
          </p>
          <p v-if="pickupMessage" class="notice-text" data-testid="pickup-message">{{ pickupMessage }}</p>
          <ul class="log">
            <li v-for="(record, index) in pickupRecords" :key="index" :data-testid="`pickup-record-${index}`">
              <span class="chip" :class="{ ok: record.accepted }">{{ record.accepted ? '已受理' : '未受理' }}</span>
              {{ record.group }} · {{ record.message }}
              <span class="muted small">{{ record.time }}</span>
            </li>
            <li v-if="!pickupRecords.length" class="muted">尚无接运请求记录</li>
          </ul>
        </article>

        <article class="panel">
          <h3>动物交接（换组时原组先交出）</h3>
          <form class="flow-form" @submit.prevent="submitTransfer">
            <label><span>交出组</span><input v-model="transferForm.from_group" data-testid="transfer-from" /></label>
            <label><span>接收组</span><input v-model="transferForm.to_group" data-testid="transfer-to" /></label>
            <label class="grow"><span>交接说明</span><input v-model="transferForm.note" data-testid="transfer-note" /></label>
            <button class="btn" data-testid="submit-transfer" type="submit" :disabled="busy">登记动物交接</button>
          </form>
          <p v-if="transferMessage" class="notice-text" data-testid="transfer-message">{{ transferMessage }}</p>
          <ul class="log">
            <li v-for="(record, index) in transferRecords" :key="index">
              {{ record.time }} · {{ record.from }} → {{ record.to }} · {{ record.message }}
            </li>
            <li v-if="!transferRecords.length" class="muted">尚无动物交接记录</li>
          </ul>
        </article>

        <article class="panel">
          <h3>返站与到站</h3>
          <form class="flow-form" @submit.prevent="submitReturnTrip">
            <label class="grow">
              <span>返站行程（由当前返站组确认）</span>
              <input v-model="returnTripForm.itinerary" data-testid="return-itinerary" />
            </label>
            <button class="btn" data-testid="submit-return-trip" type="submit" :disabled="busy">确认返站行程</button>
          </form>
          <p v-if="returnTripMessage" class="notice-text" data-testid="return-trip-message">{{ returnTripMessage }}</p>

          <form class="flow-form" @submit.prevent="submitArrival">
            <label>
              <span>到站组</span>
              <select v-model="arrivalForm.group" data-testid="arrival-group">
                <option v-for="group in detail.eligible_groups" :key="group" :value="group">{{ group }}</option>
              </select>
            </label>
            <label class="grow">
              <span>运送凭据（留空自动生成）</span>
              <input v-model="arrivalForm.credential" data-testid="arrival-credential" />
            </label>
            <button class="btn" data-testid="submit-arrival" type="submit" :disabled="busy">登记到站</button>
          </form>
          <p v-if="arrivalMessage" class="notice-text" data-testid="arrival-message">{{ arrivalMessage }}</p>
          <dl v-if="detail.handover['运送凭据']" class="kv">
            <dt>实际返站组</dt><dd data-testid="actual-return-group">{{ detail.handover['返站组'] }}</dd>
            <dt>运送凭据</dt><dd data-testid="transport-credential">{{ detail.handover['运送凭据'] }}</dd>
            <dt>到站时间</dt><dd>{{ detail.handover['到站时间'] }}</dd>
          </dl>
        </article>

        <article class="panel">
          <h3>站内接收（凭实际返站组的运送凭据）</h3>
          <form class="flow-form" @submit.prevent="submitAdmission">
            <label><span>接收人员</span><input v-model="admitForm.receiver" data-testid="admit-receiver" /></label>
            <label class="grow"><span>运送凭据</span><input v-model="admitForm.credential" data-testid="admit-credential" /></label>
            <button class="btn primary" data-testid="submit-admit" type="submit" :disabled="busy">确认收治</button>
          </form>
          <p v-if="admitMessage" class="notice-text" data-testid="admit-message">{{ admitMessage }}</p>
          <p v-if="detail.handover['收治凭据']" class="hint">
            收治凭据 {{ detail.handover['收治凭据'] }}，接收人 {{ detail.handover['接收人'] }}。
            旧放归仍为“未执行”，原接领与实际返站交接可在放归详情回查。
          </p>
        </article>
      </div>
      <p v-else class="muted">请选择一张运输交接单。</p>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  confirmPickup,
  confirmReturnTrip,
  confirmAdmission,
  getHandover,
  getFlowLists,
  registerArrival,
  transferCustody,
} from '@/api/rescue-flow'
import type { FlowRecord, HandoverDetail, PickupRecord } from '@/api/rescue-flow'
import { request } from '@/api/client'

const route = useRoute()
const router = useRouter()

const handovers = ref<FlowRecord[]>([])
const detail = ref<HandoverDetail | null>(null)
const selectedId = ref<number>(Number(route.query.handover || 0))
const listError = ref('')
const busy = ref(false)

const pickupGroup = ref('')
const pickupMessage = ref('')
const deliveryMessage = ref('')
const transferMessage = ref('')
const returnTripMessage = ref('')
const arrivalMessage = ref('')
const admitMessage = ref('')

const transferForm = reactive({ from_group: '', to_group: '', note: '换组返站，原组当场交出动物' })
const returnTripForm = reactive({ itinerary: '沿卓乃湖东岸返回救护站' })
const arrivalForm = reactive({ group: '', credential: '' })
const admitForm = reactive({ receiver: '陈小东', credential: '' })

const pickupRecords = computed<PickupRecord[]>(
  () => (detail.value?.handover['接运受理'] as PickupRecord[]) || [],
)
const transferRecords = computed(
  () => (detail.value?.handover['转交记录'] as Record<string, string>[]) || [],
)

const currentRequestId = computed(() => {
  if (!selectedId.value || !pickupGroup.value) return ''
  return localStorage.getItem(requestKey(selectedId.value, pickupGroup.value)) || ''
})

function requestKey(handoverId: number, group: string): string {
  return `rescue-pickup-request:${handoverId}:${group}`
}

/** 同一组、同一交接沿用一个请求号，用来模拟“断线后重试同一确认”。 */
function pickupRequestId(handoverId: number, group: string): string {
  const key = requestKey(handoverId, group)
  let value = localStorage.getItem(key)
  if (!value) {
    value = `pick-${handoverId}-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`
    localStorage.setItem(key, value)
  }
  return value
}

async function loadList() {
  listError.value = ''
  try {
    const data = await getFlowLists()
    handovers.value = data.handovers
    if (!selectedId.value && handovers.value.length) {
      selectedId.value = Number(handovers.value[0].id)
    }
    if (selectedId.value) await loadDetail()
  } catch (error) {
    listError.value = error instanceof Error ? error.message : '运输交接读取失败'
  }
}

async function loadDetail() {
  try {
    detail.value = await getHandover(selectedId.value)
    if (!pickupGroup.value) {
      pickupGroup.value = String(
        detail.value.current_group || detail.value.eligible_groups[0] || '',
      )
    }
    transferForm.from_group ||= String(detail.value.custody_group || '')
    transferForm.to_group ||= String(
      detail.value.eligible_groups.find((g) => g !== detail.value?.custody_group) || '',
    )
    arrivalForm.group ||= String(detail.value.current_group || detail.value.eligible_groups[0] || '')
    if (!arrivalForm.credential && detail.value.handover['运送凭据']) {
      arrivalForm.credential = String(detail.value.handover['运送凭据'])
    }
  } catch (error) {
    listError.value = error instanceof Error ? error.message : '交接详情读取失败'
  }
}

function selectHandover(id: number) {
  selectedId.value = id
  pickupMessage.value = ''
  deliveryMessage.value = ''
  transferMessage.value = ''
  returnTripMessage.value = ''
  arrivalMessage.value = ''
  admitMessage.value = ''
  void router.replace({ query: { handover: String(id) } })
  void loadDetail()
}

async function submitPickup() {
  busy.value = true
  pickupMessage.value = ''
  try {
    const requestId = pickupRequestId(selectedId.value, pickupGroup.value)
    const result = await confirmPickup(selectedId.value, {
      group: pickupGroup.value,
      request_id: requestId,
    })
    pickupMessage.value = result.message
    await loadDetail()
    await loadList()
  } catch (error) {
    pickupMessage.value = `响应中断：${error instanceof Error ? error.message : '请求未送达'}。重新打开同一交接可查询并重试。`
  } finally {
    busy.value = false
  }
}

function queryPickup() {
  const accepted = pickupRecords.value.filter((row) => row.accepted)
  const winner = detail.value?.current_group
  pickupMessage.value = winner
    ? `请求已受理：当前返站组为「${winner}」，只有该组可以继续送达。`
    : accepted.length
      ? '已有受理记录，请查看下方明细。'
      : '尚未查到被受理的接运请求，可用原请求号重试。'
}

async function attemptReleaseDelivery() {
  busy.value = true
  deliveryMessage.value = ''
  try {
    const response = await request(`/api/rescue-flow/handovers/${selectedId.value}/release-delivery`, {
      method: 'POST',
      body: JSON.stringify({ group: pickupGroup.value, request_id: 'release-attempt' }),
    })
    const result = await response.json()
    deliveryMessage.value = result.message
  } catch (error) {
    deliveryMessage.value = error instanceof Error ? error.message : '无法确认放归送达'
  } finally {
    busy.value = false
  }
}

async function submitTransfer() {
  busy.value = true
  transferMessage.value = ''
  try {
    const requestId = `transfer-${selectedId.value}-${transferForm.from_group}-${transferForm.to_group}`
    const result = await transferCustody(selectedId.value, {
      ...transferForm,
      request_id: requestId,
    })
    transferMessage.value = result.message
    await loadDetail()
  } catch (error) {
    transferMessage.value = error instanceof Error ? error.message : '交接登记失败'
  } finally {
    busy.value = false
  }
}

async function submitReturnTrip() {
  busy.value = true
  returnTripMessage.value = ''
  try {
    const result = await confirmReturnTrip(selectedId.value, {
      group: String(detail.value?.current_group || pickupGroup.value),
      itinerary: returnTripForm.itinerary,
    })
    returnTripMessage.value = result.message
    await loadDetail()
  } catch (error) {
    returnTripMessage.value = error instanceof Error ? error.message : '返站行程确认失败'
  } finally {
    busy.value = false
  }
}

async function submitArrival() {
  busy.value = true
  arrivalMessage.value = ''
  try {
    const result = await registerArrival(selectedId.value, {
      group: arrivalForm.group,
      credential: arrivalForm.credential,
    })
    arrivalMessage.value = result.message
    await loadDetail()
    if (result.data?.['运送凭据']) {
      admitForm.credential = String(result.data['运送凭据'])
    }
  } catch (error) {
    arrivalMessage.value = error instanceof Error ? error.message : '到站登记失败'
  } finally {
    busy.value = false
  }
}

async function submitAdmission() {
  busy.value = true
  admitMessage.value = ''
  try {
    const result = await confirmAdmission(selectedId.value, admitForm)
    admitMessage.value = result.message
    await loadDetail()
    await loadList()
  } catch (error) {
    admitMessage.value = error instanceof Error ? error.message : '收治确认失败'
  } finally {
    busy.value = false
  }
}

onMounted(loadList)
</script>

<style scoped>
.transport-layout { display: grid; grid-template-columns: 280px 1fr; gap: 14px; align-items: start; }
.panel { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
.panel h3 { margin: 0 0 10px; font-size: 16px; }
.handover-list ul { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
.handover-item {
  width: 100%; text-align: left; border: 1px solid var(--border); background: #f8faf8;
  border-radius: 8px; padding: 10px; display: grid; gap: 4px; cursor: pointer;
}
.handover-item.active { border-color: #175849; background: #eef5ef; }
.handover-title { font-weight: 600; font-size: 13px; }
.detail-column { display: grid; gap: 14px; }
.kv { display: grid; grid-template-columns: 96px 1fr; gap: 6px 10px; margin: 0 0 10px; font-size: 13px; }
.kv dt { color: var(--muted); }
.kv dd { margin: 0; }
.kv a { color: #1f6feb; }
.cancel-banner { background: #fff5f5; border: 1px solid #fecaca; color: #991b1b; border-radius: 8px; padding: 10px; font-size: 13px; }
.hint { color: var(--muted); font-size: 12px; line-height: 1.6; }
.flow-form { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; margin-top: 10px; }
.flow-form label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
.flow-form label.grow { flex: 1 1 220px; }
.flow-form input, .flow-form select { padding: 8px; border: 1px solid #9eafa4; border-radius: 6px; font: inherit; }
.log { list-style: none; padding: 0; margin: 10px 0 0; display: grid; gap: 6px; font-size: 12px; }
.log li { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.chip { background: #e6ede7; border-radius: 10px; padding: 1px 8px; font-size: 11px; }
.chip.ok { background: #dcfce7; color: #166534; }
.muted { color: var(--muted); }
.small { font-size: 12px; }
.notice-text { color: #166534; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 8px 12px; font-size: 13px; }
.btn.danger { border-color: #b42318; color: #b42318; }
code { background: #f1f5f9; padding: 1px 5px; border-radius: 4px; }
@media (max-width: 900px) { .transport-layout { grid-template-columns: 1fr; } }
</style>
