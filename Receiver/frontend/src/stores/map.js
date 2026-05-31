import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { getActiveDrones, getDrone } from '@/api/api'
import { getDroneLocation, LiveVisualizationStrategy, updateLiveDroneLocation } from './visualization/LiveVisualizationStrategy'
import { ReplayVisualizationStrategy } from './visualization/ReplayVisualizationStrategy'


class ActiveDrone {
  constructor(sender_id, serial_number, home_position, pilot_position) {
    this.serial_number = serial_number
    this.sender_id = sender_id
    this.show_path = false
    this.show_pilot = false
    this.show_home = false

    this.home_position = home_position
    this.pilot_position = pilot_position
  }
}

export const useMapStore = defineStore('map', () => {
  // State
  const activeDrones = ref([]) // Map of Drones keyed by sender_id
  const focusedDrone = ref(null) // The drone that is centered on the map
  const infoDrone = ref(null) // The drone that is getting displayed in the Drone Info panel

  const replayDrone = ref(null) // The drone that is being replayed
  const replayPath = ref([]) // The path that is being replayed, also reffered to as flight
  const replayTimeStep = ref(0) // The current time step of the replay

  // Computed
  const replayModeIsActive = computed(() => replayPath.value.length > 0)
  const replayLength = computed(() => replayPath.value.length)

  // Visualization strategies
  const liveStrategy = new LiveVisualizationStrategy(activeDrones)
  const replayStrategy = new ReplayVisualizationStrategy(replayDrone, replayPath, replayTimeStep)

  // Initialize
  async function loadActiveDrones() {
    try {
      const drones = await getActiveDrones()
      // Only show drones that have actual position data on the map
      const dronesWithPosition = drones.filter(d => d.position && d.position.lat != null && d.position.lng != null)
      console.log('[loadActiveDrones] Received drones:', drones.length, 'with position:', dronesWithPosition.length)
      dronesWithPosition.forEach(drone => {
        updateDroneLocation(drone.sender_id, [drone.position.lng, drone.position.lat])
      })

      activeDrones.value = dronesWithPosition.map(drone => new ActiveDrone(drone.sender_id, drone.serial_number || drone.sender_id))
    } catch (e) {
      console.error('[loadActiveDrones] Error loading drones:', e)
    }
  }

  async function setInfoDrone(sender_id) {
    const drone_dto = await getDrone(sender_id)
    infoDrone.value = drone_dto
  }

  // Drone updates
  function updateDroneLocation(sender_id, position) {
    updateLiveDroneLocation(sender_id, position)

    // 如果这是新的无人机，自动加入 activeDrones 列表
    const exists = activeDrones.value.some(d => d.sender_id === sender_id)
    if (!exists) {
      console.log(`New drone detected via WebSocket: ${sender_id}`)
      activeDrones.value.push(new ActiveDrone(sender_id, sender_id))
    }
  }

  // Register a drone without position (e.g., from OperatorIdMessage)
  function registerDrone(sender_id) {
    const exists = activeDrones.value.some(d => d.sender_id === sender_id)
    if (!exists) {
      console.log(`New drone registered (no position yet): ${sender_id}`)
      activeDrones.value.push(new ActiveDrone(sender_id, sender_id))
    }
  }

  // Replay functionality
  function setReplayPath(drone, path) {
    replayDrone.value = drone
    replayPath.value = path
    replayTimeStep.value = 0
  }

  function setReplayTimeStep(step) {
    replayTimeStep.value = step
  }

  function getVisualizationStrategy() {
    return replayModeIsActive.value ? replayStrategy : liveStrategy
  }

  function getFocusedDroneLocation() {
    if (!focusedDrone.value) return null

    if (replayModeIsActive.value) {
      return replayStrategy.getDroneFeatures().features[0].geometry.coordinates
    } else {
      return getDroneLocation(focusedDrone.value.sender_id)
    }
  }

  function getInfoDroneLocation() {
    if (!infoDrone.value) return null

    if (replayModeIsActive.value) { 
      return replayStrategy.getDroneFeatures().features[0].geometry.coordinates
    } else {
      return getDroneLocation(infoDrone.value.sender_id)
    }
  }

  return {
    // State
    activeDrones,
    focusedDrone,
    infoDrone,
    replayPath,
    replayTimeStep,
    replayModeIsActive,
    replayLength,

    // Methods
    loadActiveDrones,
    updateDroneLocation,
    registerDrone,
    setReplayPath,
    setReplayTimeStep,
    getVisualizationStrategy,
    getFocusedDroneLocation,
    getInfoDroneLocation,
    setInfoDrone,
  }
})
