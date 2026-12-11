<script lang="ts" setup>
import { ref, onMounted } from 'vue';
import { 
  getGoodsImagesByGoodsApi, 
  createGoodsImageApi, 
  deleteGoodsImageApi, 
  setGoodsMainImageApi,
} from '#/api/core/goods';
import type { GoodsImage } from '#/api/core/goods';
import { ElMessage, ElMessageBox, ElUpload } from 'element-plus';
import { Plus, Trash2, Star, Check } from '@vben/icons';
import { $t } from '@vben/locales';
import { getPublicFileUrl } from '#/api/core/file';

const props = defineProps<{
  goodsId: string;
}>();

const images = ref<GoodsImage[]>([]);
const loading = ref(false);

// 获取图片列表
async function loadImages() {
  if (!props.goodsId) return;
  try {
    loading.value = true;
    const res = await getGoodsImagesByGoodsApi(props.goodsId);
    images.value = res;
  } catch (error) {
    console.error('获取图片失败:', error);
  } finally {
    loading.value = false;
  }
}

// 处理上传
async function handleUpload(options: any) {
  const { file } = options;
  const formData = new FormData();
  formData.append('goods_id', props.goodsId);
  formData.append('file', file);
  formData.append('name', file.name);

  try {
    await createGoodsImageApi(formData);
    ElMessage.success($t('common.uploadSuccess'));
    loadImages();
  } catch (error) {
    console.error('上传失败:', error);
    ElMessage.error($t('common.uploadFailed'));
  }
}

// 删除图片
async function handleDelete(image: GoodsImage) {
  try {
    await ElMessageBox.confirm(
      $t('common.deleteConfirm'),
      $t('common.confirmTitle'),
      { type: 'warning' }
    );
    await deleteGoodsImageApi(image.id);
    ElMessage.success($t('common.deleteSuccess'));
    loadImages();
  } catch {
    // 用户取消
  }
}

// 设为封面
async function handleSetMain(image: GoodsImage) {
  try {
    await setGoodsMainImageApi(image.id);
    ElMessage.success($t('common.setSuccess'));
    loadImages();
  } catch (error) {
    console.error('设置封面失败:', error);
  }
}

onMounted(() => {
  loadImages();
});
</script>

<template>
  <div v-loading="loading" class="p-4">
    <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
      <!-- 上传按钮 -->
      <ElUpload
        class="image-uploader"
        action="#"
        :http-request="handleUpload"
        :show-file-list="false"
        accept="image/*"
      >
        <div class="uploader-box">
          <Plus class="text-3xl text-gray-400" />
          <span class="mt-2 text-sm text-gray-500">{{ $t('common.upload') }}</span>
        </div>
      </ElUpload>

      <!-- 图片列表 -->
      <div 
        v-for="image in images" 
        :key="image.id" 
        class="image-item"
        :class="{ 'is-main': image.is_main }"
      >
        <img :src="getPublicFileUrl(image.file)" class="image-content" />
        
        <!-- 操作层 -->
        <div class="image-actions">
          <!-- 设为主图按钮：常驻或高亮 -->
          <div 
            class="action-btn star-btn" 
            :class="{ 'active': image.is_main }"
            :title="$t('goods.main.mainImage') || '设为封面'"
            @click.stop="handleSetMain(image)"
          >
            <Star :fill="image.is_main ? 'currentColor' : 'none'" />
          </div>

          <!-- 删除按钮：悬浮显示 -->
          <div 
            class="action-btn delete-btn" 
            :title="$t('common.delete')"
            @click.stop="handleDelete(image)"
          >
            <Trash2 />
          </div>
        </div>

        <!-- 封面标识 -->
        <div v-if="image.is_main" class="main-badge">
          {{ $t('goods.main.mainImage') || '封面' }}
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.image-uploader {
  height: 160px;
}

.uploader-box {
  width: 100%;
  height: 160px;
  border: 2px dashed var(--el-border-color);
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: border-color 0.3s;
}

.uploader-box:hover {
  border-color: var(--el-color-primary);
}

.image-item {
  position: relative;
  height: 160px;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--el-border-color);
}

.image-item.is-main {
  border: 2px solid var(--el-color-warning);
}

.image-content {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.3s;
}

.image-item:hover .image-content {
  transform: scale(1.05);
}

.image-actions {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 8px;
  background: linear-gradient(to bottom, rgba(0,0,0,0.3) 0%, transparent 40%, transparent 60%, rgba(0,0,0,0.3) 100%);
  opacity: 0;
  transition: opacity 0.3s;
  z-index: 10;
}

.image-item:hover .image-actions {
  opacity: 1;
}

.action-btn {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.9);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
  transition: all 0.2s;
}

.action-btn:hover {
  transform: scale(1.1);
}

.star-btn {
  color: #94a3b8;
}

.star-btn.active {
  color: #fbbf24;
  background: white;
  opacity: 1 !important;
}

.delete-btn {
  color: #ef4444;
  align-self: flex-end;
}

.delete-btn:hover {
  background: #ef4444;
  color: white;
}

/* 如果是主图，星标一直显示 */
.image-item.is-main .image-actions {
  opacity: 1;
}

.image-item.is-main .star-btn {
  opacity: 1;
}

.main-badge {
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  background: rgba(251, 191, 36, 0.9);
  color: white;
  font-size: 12px;
  text-align: center;
  padding: 2px 0;
  font-weight: bold;
}
</style>
