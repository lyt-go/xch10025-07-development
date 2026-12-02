<template>
  <section class="page">
    <header class="page-head">
      <div>
        <p class="crumb"><RouterLink to="/rescue_record">救护记录</RouterLink> / 放归处置</p>
        <h2>放归处置 #{{ releaseId }}</h2>
        <p class="page-desc">旧放归即使被撤销也保留第一次准备的真实结果：原接领、取消原因和实际返站凭据都可回查。</p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="reload-release" @click="load">刷新</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>

    <template v-if="detail">
      <div class="stat-row">
        <article class="stat-card">
          <span class="stat-label">放归状态</span>
          <strong class="stat-value" data-testid="release-status">{{ detail.release.status }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">是否已执行</span>
          <strong class="stat-value" data-testid="release-executed">{{ detail.executed ? '是' : '否' }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">实际返站组</span>
          <strong class="stat-value" data-testid="release-return-group">{{ detail.actual_return['实际返站组'] || '—' }}</strong>
        </article>
      </div>

      <div class="detail-grid">
        <article class="panel">
          <h3>放归信息</h3>
          <dl class="kv">
            <dt>救护对象</dt><dd>{{ detail.release['救护对象'] }}</dd>
            <dt>救护记录</dt>
            <dd><RouterLink :to="`/rescue_record/${detail.release['救护记录ID']}`">#{{ detail.release['救护记录ID'] }}</RouterLink></dd>
            <dt>放归去向</dt><dd>{{ detail.release['放归去向'] }}</dd>
            <dt>原运输组</dt><dd>{{ detail.release['原运输组'] }}</dd>
            <dt>交接点</dt><dd>{{ detail.release['交接点'] }}</dd>
            <dt>复核</dt>
            <dd>
              <span v-if="detail.release['复核ID']" data-testid="release-recheck">本次复核 #{{ detail.release['复核ID'] }}</span>
              <span v-else class="muted">—</span>
            </dd>
            <dt>原始放归</dt>
            <dd>
              <RouterLink v-if="detail.release['原始放归ID']" :to="`/release/${detail.release['原始放归ID']}`">
                #{{ detail.release['原始放归ID'] }}
              </RouterLink>
              <span v-else class="muted">—</span>
            </dd>
          </dl>
        </article>

        <article class="panel">
          <h3>第一次准备的真实结果</h3>
          <dl class="kv">
            <dt>接领人</dt><dd data-testid="original-recipient">{{ detail.original_acceptance['接领人'] || '—' }}</dd>
            <dt>接领时间</dt><dd data-testid="original-accepted-at">{{ detail.original_acceptance['接领时间'] || '—' }}</dd>
            <dt>原去向</dt><dd>{{ detail.original_acceptance['放归去向'] || '—' }}</dd>
            <dt>取消原因</dt>
            <dd>
              <span v-if="detail.cancel_reason" class="cancel" data-testid="release-cancel-reason">{{ detail.cancel_reason }}</span>
              <span v-else class="muted">—</span>
            </dd>
            <dt>撤销时间</dt><dd>{{ detail.release['撤销时间'] || '—' }}</dd>
          </dl>
        </article>

        <article class="panel">
          <h3>实际返站凭据</h3>
          <dl class="kv">
            <dt>实际返站组</dt><dd data-testid="actual-return">{{ detail.actual_return['实际返站组'] || '—' }}</dd>
            <dt>运送凭据</dt><dd data-testid="actual-credential">{{ detail.actual_return['返站凭据'] || '—' }}</dd>
            <dt>到站时间</dt><dd>{{ detail.actual_return['到站时间'] || '—' }}</dd>
            <dt>收治凭据</dt><dd>{{ detail.handover?.['收治凭据'] || '—' }}</dd>
            <dt>接收人</dt><dd>{{ detail.handover?.['接收人'] || '—' }}</dd>
          </dl>
          <p v-if="detail.handover" class="hint">
            <RouterLink :to="`/transport?handover=${detail.handover.id}`">打开运输交接 #{{ detail.handover.id }}</RouterLink>
          </p>
        </article>

        <article v-if="detail.readmit" class="panel">
          <h3>关联再收治</h3>
          <dl class="kv">
            <dt>回执</dt><dd>#{{ detail.readmit.id }} · {{ detail.readmit['状态'] }}</dd>
            <dt>新症状</dt><dd>{{ detail.readmit['新症状'] }}</dd>
            <dt>值班医生</dt><dd>{{ detail.readmit['值班医生'] }}</dd>
            <dt>复核</dt>
            <dd>
              <span v-if="detail.readmit['复核ID']" data-testid="readmit-recheck">#{{ detail.readmit['复核ID'] }}</span>
              <span v-else class="muted">尚未复核</span>
            </dd>
          </dl>
        </article>
      </div>

      <p v-if="detail.executed" class="notice-text">该放归已实际执行。</p>
      <p v-else class="notice-text" data-testid="release-not-executed">
        该放归未执行。原接领信息与实际返站凭据均保留在本页，供后续核查。
      </p>
    </template>
    <p v-else-if="!errorMessage" class="muted">正在读取放归详情…</p>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { getRelease } from '@/api/rescue-flow'
import type { ReleaseDetail } from '@/api/rescue-flow'

const props = defineProps<{ id?: string }>()
const route = useRoute()
const releaseId = computed(() => Number(props.id ?? route.params.id))
const detail = ref<ReleaseDetail | null>(null)
const errorMessage = ref('')

async function load() {
  errorMessage.value = ''
  try {
    detail.value = await getRelease(releaseId.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '放归详情读取失败'
  }
}

onMounted(load)
watch(releaseId, load)
</script>

<style scoped>
.crumb { font-size: 12px; margin: 0 0 6px; }
.crumb a { color: #1f6feb; text-decoration: none; }
.detail-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 14px; }
.panel { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
.panel h3 { margin: 0 0 10px; font-size: 16px; }
.kv { display: grid; grid-template-columns: 96px 1fr; gap: 6px 10px; margin: 0; font-size: 13px; }
.kv dt { color: var(--muted); }
.kv dd { margin: 0; }
.kv a { color: #1f6feb; }
.cancel { color: #b42318; }
.hint { font-size: 12px; color: var(--muted); }
.muted { color: var(--muted); }
.notice-text { color: #166534; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 8px 12px; font-size: 13px; margin-top: 12px; }
</style>
