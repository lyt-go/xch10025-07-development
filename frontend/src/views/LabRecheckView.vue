<template>
  <section class="page">
    <header class="page-head">
      <div>
        <p class="crumb"><RouterLink to="/genetic_sample">遗传样本</RouterLink> / 康复复核</p>
        <h2>实验班康复复核</h2>
        <p class="page-desc">从遗传样本回查本次要复核的是哪一张救护记录；复核结果只用于这只动物的下一次放归。</p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="recheck-refresh" @click="loadContext">读取</button>
      </div>
    </header>

    <form class="flow-form panel" @submit.prevent="loadContext">
      <label class="grow">
        <span>遗传样本编号</span>
        <input v-model="sampleCode" data-testid="recheck-sample" placeholder="例如 DNA-CLA-034" />
      </label>
      <button class="btn primary" data-testid="recheck-query" type="submit" :disabled="busy">回查复核对象</button>
    </form>

    <p v-if="errorMessage" class="error-text" data-testid="recheck-error">{{ errorMessage }}</p>
    <p v-if="message" class="notice-text" data-testid="recheck-message">{{ message }}</p>

    <div v-if="context" class="detail-grid">
      <article class="panel">
        <h3>样本来源（只读）</h3>
        <dl class="kv">
          <dt>样本编号</dt><dd>{{ context.sample['样本编号'] }}</dd>
          <dt>来源个体</dt><dd data-testid="sample-animal">{{ context.sample['来源个体'] }}</dd>
          <dt>采集日期</dt><dd>{{ context.sample['采集日期'] }}</dd>
          <dt>采集人</dt><dd>{{ context.sample['采集人'] }}</dd>
          <dt>原始备注</dt><dd class="small">{{ context.sample_original_rescue }}</dd>
        </dl>
        <p class="hint">样本保留原采集个体与旧救护记录，复核不会改写样本本身。</p>
      </article>

      <article class="panel">
        <h3>本次需要复核的救护记录</h3>
        <template v-if="context.target_rescue">
          <dl class="kv">
            <dt>救护记录</dt>
            <dd>
              <RouterLink :to="`/rescue_record/${context.target_rescue_id}`" data-testid="target-rescue">
                #{{ context.target_rescue_id }}
              </RouterLink>
              （再收治）
            </dd>
            <dt>救护对象</dt><dd>{{ context.target_rescue['救护对象'] }}</dd>
            <dt>新症状</dt><dd>{{ context.target_rescue['伤病情況'] }}</dd>
            <dt>再收治回执</dt><dd>#{{ context.readmit.id }} · {{ context.readmit['状态'] }}</dd>
            <dt>旧救护记录</dt>
            <dd>
              <RouterLink v-for="row in context.old_rescue_records" :key="row.id" :to="`/rescue_record/${row.id}`">
                #{{ row.id }}
              </RouterLink>
            </dd>
            <dt>旧放归</dt>
            <dd>
              <RouterLink v-if="context.old_release" :to="`/release/${context.old_release.id}`">
                #{{ context.old_release.id }} · {{ context.old_release.status }}
              </RouterLink>
            </dd>
          </dl>
        </template>
        <p v-else class="muted">该样本对应个体当前没有待复核的再收治记录。</p>
      </article>

      <article v-if="context.target_rescue && context.readmit['状态'] !== '复核康复'" class="panel wide">
        <h3>登记本次复核结果</h3>
        <form class="flow-form" @submit.prevent="submitRecheck">
          <label>
            <span>复核结果</span>
            <select v-model="recheckForm.result" data-testid="recheck-result">
              <option value="完全康复">完全康复</option>
              <option value="未完全康复">未完全康复</option>
            </select>
          </label>
          <label>
            <span>复核人（实验班）</span>
            <input v-model="recheckForm.reviewer" data-testid="recheck-reviewer" />
          </label>
          <label class="grow">
            <span>复核说明</span>
            <input v-model="recheckForm.note" data-testid="recheck-note" />
          </label>
          <button class="btn primary" data-testid="submit-recheck" type="submit" :disabled="busy">
            {{ busy ? '提交中…' : '登记复核' }}
          </button>
        </form>
      </article>

      <article v-else-if="context.existing_rechecks.length" class="panel wide">
        <h3>复核记录</h3>
        <ul class="chain">
          <li v-for="row in context.existing_rechecks" :key="row.id">
            复核 #{{ row.id }} · {{ row['复核结果'] }} · {{ row['复核人'] }} · {{ row['复核时间'] }}
          </li>
        </ul>
        <p class="hint">
          复核康复已登记，医生可回到
          <RouterLink :to="`/rescue_record/${context.target_rescue_id}`">救护记录 #{{ context.target_rescue_id }}</RouterLink>
          提交新的放归申请。
        </p>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'

import { getRecheckContext, registerRecheck } from '@/api/rescue-flow'
import type { RecheckContext } from '@/api/rescue-flow'

const route = useRoute()
const sampleCode = ref(String(route.query.sample || 'DNA-CLA-034'))
const context = ref<RecheckContext | null>(null)
const errorMessage = ref('')
const message = ref('')
const busy = ref(false)
const recheckForm = reactive({ result: '完全康复', reviewer: '李雪茹', note: '旧伤愈合，活动正常' })

async function loadContext() {
  errorMessage.value = ''
  message.value = ''
  try {
    const result = await getRecheckContext(sampleCode.value)
    if (!result.ok) throw new Error(result.message)
    context.value = result.data
  } catch (error) {
    context.value = null
    errorMessage.value = error instanceof Error ? error.message : '复核对象回查失败'
  }
}

async function submitRecheck() {
  busy.value = true
  errorMessage.value = ''
  message.value = ''
  try {
    const result = await registerRecheck({
      sample_code: sampleCode.value,
      reviewer: recheckForm.reviewer,
      result: recheckForm.result,
      note: recheckForm.note,
    })
    if (!result.ok) throw new Error(result.message)
    message.value = result.message
    await loadContext()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '复核登记失败'
  } finally {
    busy.value = false
  }
}

onMounted(loadContext)
</script>

<style scoped>
.crumb { font-size: 12px; margin: 0 0 6px; }
.crumb a { color: #1f6feb; text-decoration: none; }
.panel { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
.panel h3 { margin: 0 0 10px; font-size: 16px; }
.detail-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 14px; margin-top: 14px; }
.panel.wide { grid-column: 1 / -1; }
.kv { display: grid; grid-template-columns: 104px 1fr; gap: 6px 10px; margin: 0; font-size: 13px; }
.kv dt { color: var(--muted); }
.kv dd { margin: 0; }
.kv a { color: #1f6feb; }
.flow-form { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; }
.flow-form.panel { margin-bottom: 14px; }
.flow-form label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
.flow-form label.grow { flex: 1 1 220px; }
.flow-form input, .flow-form select { padding: 8px; border: 1px solid #9eafa4; border-radius: 6px; font: inherit; }
.chain { list-style: none; padding: 0; margin: 0 0 8px; display: grid; gap: 6px; font-size: 13px; }
.hint { color: var(--muted); font-size: 13px; line-height: 1.6; }
.muted { color: var(--muted); }
.small { font-size: 12px; }
.notice-text { color: #166534; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 8px 12px; font-size: 13px; }
</style>
