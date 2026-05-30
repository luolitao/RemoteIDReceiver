<template>
  <div class="absolute h-full w-full content-center">
    <div class="flex flex-col items-center content-center max-w-md mx-auto">
      <h1 class="text-center text-2xl font-bold mb-6">Drone Sniffer Setup</h1>

      <!-- 地图源选择 -->
      <div class="w-full mb-4">
        <label class="block text-sm font-medium mb-2">选择地图源：</label>
        <select v-model="selectedProvider" class="w-full border rounded p-2">
          <option value="">-- 请选择 --</option>
          <option value="amap_vec">高德地图 - 矢量</option>
          <option value="amap_img">高德地图 - 卫星</option>
          <option value="tdt_vec">天地图 - 矢量</option>
          <option value="tdt_img">天地图 - 影像</option>
        </select>
      </div>

      <button
        :disabled="!selectedProvider"
        class="button mt-4 px-8 py-2 bg-blue-500 text-white rounded disabled:opacity-50 disabled:cursor-not-allowed hover:bg-blue-600"
        @click="applySettings()"
      >
        开始使用
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const selectedProvider = ref('')

function applySettings() {
  const params = new URLSearchParams()
  params.set('style', selectedProvider.value)

  const newUrl = window.location.origin + window.location.pathname + '?' + params.toString()
  window.location.href = newUrl
}
</script>
