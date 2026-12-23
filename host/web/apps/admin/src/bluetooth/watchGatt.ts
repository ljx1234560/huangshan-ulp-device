import { parseLive, type LivePoint } from './liveFrame'

// UUIDs are in browser byte order. See ble_service.c and vp_ble_chat_gatt.c.
export const watchName = 'VelaPet-BLE'
const diagnostics = '01000000-0000-0000-0074-6550616c6556'
const valueUuid = '02000000-0000-0000-0074-6550616c6556'
const liveUuid = '04000000-0000-0000-0074-6550616c6556'
const sync = '7a820001-64d7-4c8d-a4c8-7a2f6f656c61'
const infoUuid = '7a820004-64d7-4c8d-a4c8-7a2f6f656c61'
const statusUuid = '7a820005-64d7-4c8d-a4c8-7a2f6f656c61'

// Keep Web Bluetooth objects outside Vue proxies. Only expose read operations.
interface Characteristic {
  readValue(): Promise<DataView>
}
interface Service {
  getCharacteristic(uuid: string): Promise<Characteristic>
}
interface Server {
  connect(): Promise<Server>
  disconnect(): void
  getPrimaryService(uuid: string): Promise<Service>
}
interface Device extends EventTarget {
  name?: string
  gatt?: Server
}
export interface Bluetooth {
  getDevices?(): Promise<Device[]>
  requestDevice(options: {
    filters: Array<{ name: string } | { services: string[] }>
    optionalServices: string[]
  }): Promise<Device>
}
export interface WatchInfo {
  serial?: string
  version?: number
  transfer?: string
  note?: string
}
export interface Watch {
  open(): Promise<WatchInfo>
  read(): Promise<DataView>
  live?: () => Promise<LivePoint>
  close(): void
}

export function parseValue(view: DataView) {
  if (view.byteLength !== 4) throw new RangeError('invalid diagnostic length')
  const bytes = new Uint8Array(view.buffer, view.byteOffset, view.byteLength)
  return {
    hex: Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join(' ').toUpperCase(),
    value: view.getUint32(0, true),
  }
}

async function readJson(service: Service, uuid: string) {
  const value = await (await service.getCharacteristic(uuid)).readValue()
  if (value.byteLength > 512) throw new RangeError()
  return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(value))
}

// Sync v1 is optional. Its presence alone does not imply history support.
async function readInfo(server: Server): Promise<WatchInfo> {
  const result: WatchInfo = {}
  try {
    const service = await server.getPrimaryService(sync)
    const info = await readJson(service, infoUuid)
    if (typeof info?.serialNumber !== 'string' || !/^[A-Za-z0-9._-]{1,64}$/.test(info.serialNumber)
        || info.protocolVersion !== 1) throw new Error()
    result.serial = info.serialNumber
    result.version = info.protocolVersion
    const status = await readJson(service, statusUuid)
    if (!['idle', 'streaming', 'waiting_ack', 'error'].includes(status?.state)) throw new Error()
    result.transfer = status.state
  } catch (error) {
    result.note = error instanceof Error && error.name === 'NotFoundError'
      ? '固件未提供完整的 Sync v1 信息' : '部分扩展信息无法读取'
  }
  return result
}

export class GrantError extends Error {}

async function granted(bluetooth: Bluetooth) {
  if (!bluetooth.getDevices) throw new GrantError('当前浏览器不支持读取授权记录，请使用选表按钮。')
  const matches = (await bluetooth.getDevices()).filter(d => d.name === watchName)
  if (matches.length !== 1) throw new GrantError(matches.length
    ? '有多块同名手表，请手动选表。' : '此站点没有已授权的手表，请先选择并连接手表。')
  return matches[0]!
}

export async function chooseWatch(bluetooth: Bluetooth, onLost: () => void, reuse = false): Promise<Watch> {
  // Match either packet independently. Older builds only expose the name.
  const device = reuse ? await granted(bluetooth) : await bluetooth.requestDevice({
    filters: [{ name: watchName }, { services: [diagnostics] }],
    optionalServices: [diagnostics, sync],
  })
  const server = device.gatt
  if (!server) throw new Error('missing GATT')
  let reader: Characteristic
  let closed = false
  const watch: Watch = {
    async open() {
      device.addEventListener('gattserverdisconnected', onLost)
      await server.connect()
      if (closed) {
        server.disconnect()
        throw new Error('cancelled')
      }
      const service = await server.getPrimaryService(diagnostics)
      reader = await service.getCharacteristic(valueUuid)
      if (closed) throw new Error('cancelled')
      try {
        const live = await service.getCharacteristic(liveUuid)
        watch.live = async () => parseLive(await live.readValue())
      } catch (error) {
        if (!(error instanceof Error && error.name === 'NotFoundError')) throw error
      }
      if (closed) throw new Error('cancelled')
      return readInfo(server)
    },
    read: () => reader.readValue(),
    close() {
      closed = true
      device.removeEventListener('gattserverdisconnected', onLost)
      server.disconnect()
    },
  }
  return watch
}

// A local fixture for presentations. It never calls a browser Bluetooth API.
export function simulatedWatch(): Watch {
  let cursor = 0
  let sequence = 0
  let steps = 1236
  const delays = [34, 52, 37, 45, 71, 48, 35, 62, 44, 39]
  return {
    async open() {
      return { serial: 'SIM-001', version: 1, transfer: 'idle' }
    },
    async read() {
      await new Promise(resolve => setTimeout(resolve, delays[cursor % delays.length]))
      const view = new DataView(new ArrayBuffer(4))
      view.setUint32(0, ++cursor, true)
      return view
    },
    async live() {
      const activity = [1, 2, 3, 3][Math.floor(sequence / 5) % 4]!
      if (activity === 3) steps += 2
      return {
        time: Date.now(), sequence: sequence++ % 256, activity, steps,
        battery: 82, millivolts: 3960 + (sequence % 5) * 3,
        pet: { level: 5, exp: 320, target: 550 },
      }
    },
    close() {},
  }
}
