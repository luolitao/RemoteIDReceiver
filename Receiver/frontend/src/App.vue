<template>
  <SetupView v-if="!mapType"></SetupView>
  <MapView v-else :mapType="mapType" :defaultCenter="defaultCenter"></MapView>
</template>

<script setup>
import SetupView from './components/SetupView.vue'
import MapView from './components/MapView.vue'
import { ref, onMounted } from 'vue'
import { initWebSocket } from './api/api'

// 默认中心点：广州 [lat, lng]（Leaflet 格式）
const DEFAULT_CENTER = [23.129, 113.264]

// 通过 IP 定位获取大致位置（使用不限制 CORS 的服务）
async function fetchIpLocation() {
  // 尝试多个 IP 定位服务
  const services = [
    async () => {
      const resp = await fetch('https://api.ip.sb/geoip/')
      if (resp.ok) {
        const data = await resp.json()
        if (data.latitude && data.longitude) {
          return [data.latitude, data.longitude]
        }
      }
      return null
    },
    async () => {
      const resp = await fetch('https://ipapi.co/json/')
      if (resp.ok) {
        const data = await resp.json()
        if (data.latitude && data.longitude) {
          return [data.latitude, data.longitude]
        }
      }
      return null
    },
  ]

  for (const service of services) {
    try {
      const result = await service()
      if (result) return result
    } catch {
      // 尝试下一个服务
    }
  }

  return null
}

// 从 URL 参数读取地图配置
function getUrlParams() {
  const params = new URLSearchParams(window.location.search)
  return {
    style: params.get('style'),
  }
}

const mapType = ref(null)
const defaultCenter = ref(DEFAULT_CENTER)

onMounted(async () => {
  initWebSocket()

  // 并行获取 IP 定位
  const ipLocation = await fetchIpLocation()
  if (ipLocation) {
    defaultCenter.value = ipLocation
  }

  const urlParams = getUrlParams()

  const styleProvider = urlParams.style || import.meta.env.VITE_MAP_STYLE || 'amap_vec'
  const validTypes = ['amap_vec', 'amap_img', 'tdt_vec', 'tdt_img']
  if (validTypes.includes(styleProvider)) {
    mapType.value = styleProvider
  } else {
    mapType.value = 'amap_vec'
  }
})
</script>
