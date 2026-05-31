<template>
  <div class="app flex flex-row h-full">
    <!-- Sidebar: Drone list -->
    <AllDroneListPanel class="animate-margin w-96 bg-white z-10 inline-block" :class="{ '-ml-96': !showAllDrones }" />

    <!-- Main Page-->
    <div class="w-full inline-block relative">
      <!-- Map -->
      <div id="background_map" class="h-full" />

      <!-- Icons -->
      <div class="icons absolute top-0 z-[1000]">
        <SettingsPanel class="bg-white" :currentMapType="currentMapType" @map-type-change="switchMap" />
        <div
          class="bg-white w-16 h-16 m-4 shadow-xl rounded-full text-center content-center cursor-pointer select-none"
          @click="toggleDroneList">
          <font-awesome-icon :icon="faClockRotateLeft" size="xl" />
        </div>
      </div>

      <!-- Logo -->
      <div class="absolute top-0 right-0 z-[1000]">
        <img :src="cydLogo" alt="CYD Logo" class="w-16 h-auto m-4 rounded-lg shadow-xl" />
      </div>

      <!-- Info Panels -->
      <div class="absolute bottom-0 z-[1000]">
        <DroneInfoPanel class="m-4 p-4" @fly-to="flyToLocation" />
        <ActiveDoneListPanel v-if="!replayModeIsActive" class="m-4 p-4" @fly-to="flyToLocation" />
        <ReplayControls v-if="replayModeIsActive" class="m-4 p-4" />
      </div>
    </div>
  </div>
</template>

<script setup>
// Vue imports
import { onMounted, ref, watch, nextTick } from 'vue'
import { storeToRefs } from 'pinia'

// Component imports
import SettingsPanel from './map-panels/SettingsPanel.vue'
import ActiveDoneListPanel from './map-panels/ActiveDoneListPanel.vue'
import AllDroneListPanel from './map-panels/AllDroneListPanel.vue'
import DroneInfoPanel from './map-panels/DroneInfoPanel.vue'
import ReplayControls from './map-panels/ReplayControls.vue'

// Store imports
import { useMapStore } from '@/stores/map'

// Leaflet imports
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

// Icon imports
import { faClockRotateLeft } from '@fortawesome/free-solid-svg-icons'
import { FontAwesomeIcon } from '@fortawesome/vue-fontawesome'
import droneIcon from '../assets/img/drone_128.png'
import markerIconHome from '../assets/img/marker_home.png'
import markerIconPilot from '../assets/img/marker_pilot.png'
import cydLogo from '../assets/img/cyd.jpg'

// Props
const props = defineProps({
  mapType: {
    type: String,
    default: 'amap_vec', // amap_vec | amap_img | tdt_vec | tdt_img
  },
  defaultCenter: {
    type: Array,
    default: () => [23.129, 113.264], // 广州 [lat, lng] — Leaflet 格式
  },
  defaultZoom: {
    type: Number,
    default: 5,
  },
})

// 瓦片图层配置（Leaflet TileLayer URL 格式）
const TILE_LAYERS = {
  amap_vec: {
    url: 'https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}',
    options: { subdomains: '1234', maxZoom: 18, attribution: '&copy; 高德地图' },
  },
  amap_img: {
    url: 'https://webst0{s}.is.autonavi.com/appmaptile?style=6&x={x}&y={y}&z={z}',
    options: { subdomains: '1234', maxZoom: 18, attribution: '&copy; 高德地图' },
  },
  tdt_vec: {
    url: 'https://t{s}.tianditu.gov.cn/vec_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=vec&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}',
    options: { subdomains: '01234567', maxZoom: 18, attribution: '&copy; 天地图' },
  },
  tdt_img: {
    url: 'https://t{s}.tianditu.gov.cn/img_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=img&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}',
    options: { subdomains: '01234567', maxZoom: 18, attribution: '&copy; 天地图' },
  },
}

// State
const map = ref(null)
const tileLayer = ref(null)
const showAllDrones = ref(false)
const inAnimation = ref(false)
const currentMapType = ref(props.mapType)

// Leaflet layers cache
const droneMarkers = ref({})
const pilotMarkers = ref({})
const homeMarkers = ref({})
const pathPolylines = ref({})
const infoPopup = ref(null)

// Store initialization
const mapStore = useMapStore()
const { replayModeIsActive, focusedDrone, infoDrone, activeDrones } = storeToRefs(mapStore)

// 自定义图标
const droneIconInstance = L.icon({
  iconUrl: droneIcon,
  iconSize: [32, 32],
  iconAnchor: [16, 16],
  className: 'drone-marker',
})

const homeIconInstance = L.icon({
  iconUrl: markerIconHome,
  iconSize: [32, 32],
  iconAnchor: [16, 16],
})

const pilotIconInstance = L.icon({
  iconUrl: markerIconPilot,
  iconSize: [32, 32],
  iconAnchor: [16, 16],
})

// Map initialization
const initializeMap = () => {
  const config = TILE_LAYERS[props.mapType] || TILE_LAYERS.amap_vec

  map.value = L.map('background_map', {
    center: props.defaultCenter,
    zoom: props.defaultZoom,
    zoomControl: true,
    attributionControl: true,
  })

  tileLayer.value = L.tileLayer(config.url, config.options).addTo(map.value)

  // 创建 popup
  infoPopup.value = L.popup({ offset: [0, -25], closeButton: false })

  // 地图拖拽时取消聚焦
  map.value.on('dragstart', () => {
    focusedDrone.value = null
  })

  startRenderLoop()
}

// 更新 marker（Leaflet 使用 lat/lng 顺序，GeoJSON 是 lng/lat）
function updateMarker(cache, id, position, icon) {
  if (!position || position.length < 2) {
    if (cache[id]) {
      cache[id].remove()
      delete cache[id]
    }
    return
  }

  // GeoJSON coordinates: [lng, lat] -> Leaflet: [lat, lng]
  const latlng = [position[1], position[0]]

  if (cache[id]) {
    cache[id].setLatLng(latlng)
  } else {
    const marker = L.marker(latlng, { icon })
    marker.addTo(map.value)

    // 点击事件（仅无人机 marker）
    marker.on('click', () => {
      const drone = activeDrones.value.find(d => d.sender_id === id)
      if (drone) {
        mapStore.setInfoDrone(id)
        const allShown = drone.show_home && drone.show_path && drone.show_pilot
        if (allShown) {
          drone.show_home = false
          drone.show_path = false
          drone.show_pilot = false
        } else {
          drone.show_home = true
          drone.show_path = true
          drone.show_pilot = true
        }
      }
    })

    cache[id] = marker
  }
}

// 更新折线（GeoJSON lng/lat -> Leaflet lat/lng）
function updatePolyline(cache, id, path) {
  if (!path || path.length < 2) {
    if (cache[id]) {
      cache[id].remove()
      delete cache[id]
    }
    return
  }

  // 转换坐标：[lng, lat] -> [lat, lng]
  const latlngs = path.map(c => [c[1], c[0]])

  if (cache[id]) {
    cache[id].setLatLngs(latlngs)
  } else {
    const polyline = L.polyline(latlngs, {
      color: '#34a8bf',
      weight: 5,
      opacity: 0.8,
      lineJoin: 'round',
      lineCap: 'round',
    })
    polyline.addTo(map.value)
    cache[id] = polyline
  }
}

// Render loop
const startRenderLoop = () => {
  const render = () => {
    if (!map.value) {
      requestAnimationFrame(render)
      return
    }

    // Center map on focused drone if any
    const focusDroneLocation = mapStore.getFocusedDroneLocation()
    if (focusDroneLocation && !inAnimation.value) {
      map.value.setView([focusDroneLocation[1], focusDroneLocation[0]], map.value.getZoom(), { animate: false })
    }

    // Show info drone popup if any
    const infoDroneLocation = mapStore.getInfoDroneLocation()
    if (infoDroneLocation && infoDrone.value && !inAnimation.value) {
      infoPopup.value
        .setLatLng([infoDroneLocation[1], infoDroneLocation[0]])
        .setContent(infoDrone.value.serial_number || 'Unknown')
        .openOn(map.value)
    } else {
      infoPopup.value.removeFrom(map.value)
    }

    // Update drone positions
    const strategy = mapStore.getVisualizationStrategy()

    // 更新路径
    const paths = strategy.getPaths()
    if (paths && paths.features) {
      const currentPathIds = new Set()
      paths.features.forEach((feature, idx) => {
        const id = feature.properties?.sender_id || `path-${idx}`
        currentPathIds.add(id)
        const coords = feature.geometry?.coordinates || []
        updatePolyline(pathPolylines.value, id, coords)
      })
      Object.keys(pathPolylines.value).forEach(id => {
        if (!currentPathIds.has(id)) {
          pathPolylines.value[id].remove()
          delete pathPolylines.value[id]
        }
      })
    }

    // 更新无人机
    const drones = strategy.getDroneFeatures()
    if (drones && drones.features) {
      const currentDroneIds = new Set()
      drones.features.forEach(feature => {
        const id = feature.properties?.sender_id || 'unknown'
        currentDroneIds.add(id)
        updateMarker(droneMarkers.value, id, feature.geometry?.coordinates, droneIconInstance)
      })
      Object.keys(droneMarkers.value).forEach(id => {
        if (!currentDroneIds.has(id)) {
          droneMarkers.value[id].remove()
          delete droneMarkers.value[id]
        }
      })
    }

    // 更新飞行员
    const pilots = strategy.getPilotFeatures()
    if (pilots && pilots.features) {
      const currentPilotIds = new Set()
      pilots.features.forEach((feature, idx) => {
        const id = feature.properties?.sender_id || `pilot-${idx}`
        currentPilotIds.add(id)
        updateMarker(pilotMarkers.value, id, feature.geometry?.coordinates, pilotIconInstance)
      })
      Object.keys(pilotMarkers.value).forEach(id => {
        if (!currentPilotIds.has(id)) {
          pilotMarkers.value[id].remove()
          delete pilotMarkers.value[id]
        }
      })
    }

    // 更新 Home
    const homes = strategy.getHomeFeatures()
    if (homes && homes.features) {
      const currentHomeIds = new Set()
      homes.features.forEach((feature, idx) => {
        const id = feature.properties?.sender_id || `home-${idx}`
        currentHomeIds.add(id)
        updateMarker(homeMarkers.value, id, feature.geometry?.coordinates, homeIconInstance)
      })
      Object.keys(homeMarkers.value).forEach(id => {
        if (!currentHomeIds.has(id)) {
          homeMarkers.value[id].remove()
          delete homeMarkers.value[id]
        }
      })
    }

    setTimeout(() => requestAnimationFrame(render), 10)
  }

  render()
}

// Navigation
const flyToLocation = (coordinates) => {
  if (!map.value) return
  inAnimation.value = true
  // GeoJSON [lng, lat] -> Leaflet [lat, lng]
  map.value.flyTo([coordinates[1], coordinates[0]], 18, { duration: 0.6 })
  setTimeout(() => {
    inAnimation.value = false
  }, 1000)
}

// UI handlers
const toggleDroneList = () => {
  showAllDrones.value = !showAllDrones.value
}

// 动态切换地图源（无需刷新页面）
const switchMap = (newMapType) => {
  if (newMapType === currentMapType.value) return
  currentMapType.value = newMapType

  // 移除旧瓦片层
  if (tileLayer.value && map.value) {
    map.value.removeLayer(tileLayer.value)
  }

  // 添加新瓦片层
  const config = TILE_LAYERS[newMapType] || TILE_LAYERS.amap_vec
  tileLayer.value = L.tileLayer(config.url, config.options).addTo(map.value)

  // 更新 URL 参数（无刷新）
  const params = new URLSearchParams(window.location.search)
  params.set('style', newMapType)
  const newUrl = window.location.origin + window.location.pathname + '?' + params.toString()
  window.history.replaceState({}, '', newUrl)
}

// Lifecycle hooks
onMounted(async () => {
  await mapStore.loadActiveDrones()
  await nextTick()
  initializeMap()
})

// Remove info drone popup when info drone is removed
watch(infoDrone, () => {
  if (!infoDrone.value && infoPopup.value) {
    infoPopup.value.removeFrom(map.value)
  }
})

</script>

<style>
.animate-margin {
  transition: margin-left 100ms ease-out;
}

.app {
  background-color: aqua;
}
</style>
