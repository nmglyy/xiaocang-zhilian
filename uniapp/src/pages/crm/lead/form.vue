<script setup lang="ts">
import type { CrmLeadCreateInput } from '@/api/crm'
import { createCrmLead } from '@/api/crm'
import { reactive, ref } from 'vue'

definePage({
  name: 'crm-lead-form',
  style: {
    navigationBarTitleText: '新建线索',
  },
})

const formRef = ref()
const loading = ref(false)
const form = reactive<CrmLeadCreateInput>({
  name: '',
  company: '',
  phone: '',
  email: '',
  source: 'manual',
  intent_category: '',
  remark: '',
})

const sourceOptions = [
  { label: '手工', value: 'manual' },
  { label: '企微', value: 'wecom' },
  { label: '外呼', value: 'call' },
  { label: '转介绍', value: 'referral' },
  { label: '门店', value: 'store' },
  { label: '导入', value: 'import' },
]

async function handleSubmit() {
  try {
    const { valid, errors } = await formRef.value.validate()
    if (!valid)
      return uni.showToast({ title: errors[0].message, icon: 'none' })

    loading.value = true
    const payload: CrmLeadCreateInput = {
      name: form.name.trim(),
      company: form.company?.trim() || undefined,
      phone: form.phone?.trim() || undefined,
      email: form.email?.trim() || undefined,
      source: form.source || 'manual',
      intent_category: form.intent_category?.trim() || undefined,
      remark: form.remark?.trim() || undefined,
    }
    const lead = await createCrmLead(payload)
    uni.showToast({ title: '创建成功', icon: 'success' })
    setTimeout(() => {
      uni.redirectTo({ url: `/pages/crm/lead/detail?id=${lead.id}` })
    }, 400)
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '创建失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}
</script>

<template>
  <view class="page">
    <wd-form ref="formRef" :model="form">
      <wd-cell-group border>
        <wd-input
          v-model="form.name"
          label="姓名"
          label-width="100px"
          prop="name"
          clearable
          placeholder="必填"
          :rules="[{ required: true, message: '请输入姓名' }]"
        />
        <wd-input
          v-model="form.company"
          label="公司"
          label-width="100px"
          clearable
          placeholder="选填"
        />
        <wd-input
          v-model="form.phone"
          label="手机"
          label-width="100px"
          clearable
          placeholder="选填"
        />
        <wd-input
          v-model="form.email"
          label="邮箱"
          label-width="100px"
          clearable
          placeholder="选填"
        />
        <wd-cell title="来源" title-width="100px" center>
          <wd-radio-group v-model="form.source" shape="button" checked-color="var(--wot-color-theme)">
            <wd-radio
              v-for="opt in sourceOptions"
              :key="opt.value"
              :value="opt.value"
            >
              {{ opt.label }}
            </wd-radio>
          </wd-radio-group>
        </wd-cell>
        <wd-input
          v-model="form.intent_category"
          label="意向"
          label-width="100px"
          clearable
          placeholder="选填"
        />
        <wd-textarea
          v-model="form.remark"
          label="备注"
          label-width="100px"
          placeholder="选填"
          :maxlength="500"
          show-word-limit
        />
      </wd-cell-group>
    </wd-form>

    <view class="footer">
      <wd-button type="primary" block size="large" :loading="loading" @click="handleSubmit">
        保存
      </wd-button>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding: 24rpx;
  padding-bottom: 48rpx;
}

.footer {
  margin-top: 40rpx;
}
</style>
