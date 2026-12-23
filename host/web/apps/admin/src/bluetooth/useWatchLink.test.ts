import { afterEach, describe, expect, it, vi } from 'vitest'
import { sampleCsv, useWatchLink } from './useWatchLink'
import { parseValue, type Bluetooth } from './watchGatt'

const serviceUuid = '01000000-0000-0000-0074-6550616c6556'
const diagUuid = '02000000-0000-0000-0074-6550616c6556'
const liveUuid = '04000000-0000-0000-0074-6550616c6556'
const syncUuid = '7a820001-64d7-4c8d-a4c8-7a2f6f656c61'
const value = () => new DataView(new Uint8Array([99, 1, 2, 3, 255, 99]).buffer, 1, 4)
const json = (obj: unknown) => new DataView(new TextEncoder().encode(JSON.stringify(obj)).buffer)

function fake(withSync = false) {
  const readValue = vi.fn(async () => value())
  const getCharacteristic = vi.fn(async (uuid: string) => {
    if (uuid === diagUuid) return { readValue }
    if (uuid === liveUuid) throw new DOMException('absent', 'NotFoundError')
    if (uuid === '7a820004-64d7-4c8d-a4c8-7a2f6f656c61') {
      return { readValue: async () => json({ serialNumber: 'VP-TEST', protocolVersion: 1, extra: 'ignored' }) }
    }
    if (uuid === '7a820005-64d7-4c8d-a4c8-7a2f6f656c61') {
      return { readValue: async () => json({ state: 'idle' }) }
    }
    throw new Error('unexpected characteristic')
  })
  const disconnect = vi.fn()
  const getPrimaryService = vi.fn(async (uuid: string) => {
    if (uuid === serviceUuid || (withSync && uuid === syncUuid)) return { getCharacteristic }
    throw new DOMException('unavailable', 'NotFoundError')
  })
  const gatt = { getPrimaryService, disconnect, async connect() { return this } }
  const device = Object.assign(new EventTarget(), { gatt })
  const requestDevice = vi.fn<Bluetooth['requestDevice']>(async () => device)
  const link = useWatchLink({ requestDevice }, true)
  return { link, device, disconnect, requestDevice, getPrimaryService, getCharacteristic, readValue }
}

afterEach(() => { vi.useRealTimers() })

describe('admin watch link', () => {
  it('parses offset DataViews as unsigned little endian and rejects truncated or oversized frames', () => {
    expect(parseValue(value())).toEqual({ hex: '01 02 03 FF', value: 0xff030201 })
    for (const len of [0, 3, 5, 20]) expect(() => parseValue(new DataView(new ArrayBuffer(len)))).toThrow()
  })

  it('matches either the name or the diagnostic service, verifies a read and tolerates missing Sync v1', async () => {
    const f = fake()
    await f.link.connect('ble')
    expect(f.requestDevice).toHaveBeenCalledWith({
      filters: [{ name: 'VelaPet-BLE' }, { services: [serviceUuid] }],
      optionalServices: [serviceUuid, syncUuid],
    })
    expect(f.getCharacteristic.mock.calls).toEqual([[diagUuid], [liveUuid]])
    expect(f.link.streaming.value).toBe(false)
    expect(f.link.liveNotice.value).toContain('仅支持诊断')
    expect(f.link.stage.value).toBe('ready')
    expect(f.link.info.value.note).toMatch(/Sync/)
    expect(f.link.samples.value[0]?.result?.hex).toBe('01 02 03 FF')
    f.link.disconnect()
    expect(f.disconnect).toHaveBeenCalledOnce()
  })

  it('only reads allowlisted metadata on extended firmware', async () => {
    const f = fake(true)
    await f.link.connect('ble')
    expect(f.link.info.value).toEqual({ serial: 'VP-TEST', version: 1, transfer: 'idle' })
    expect(f.getCharacteristic).toHaveBeenCalledTimes(4)
  })

  it('keeps unsupported or insecure contexts and simulations away from the picker', async () => {
    vi.useFakeTimers()
    const { requestDevice } = fake()
    const link = useWatchLink({ requestDevice }, false)
    expect(useWatchLink(undefined, true).unavailable).toBeTruthy()
    await link.connect('ble')
    const demo = link.connect('demo')
    await vi.advanceTimersByTimeAsync(100)
    await demo
    expect(requestDevice).not.toHaveBeenCalled()
    expect(sampleCsv(link.source.value, link.samples.value)).toMatch(/\r\ndemo,.*ok,01 00 00 00,1$/)
  })

  it('handles picker cancellation and ignores a late picker after leaving', async () => {
    const f = fake()
    f.requestDevice.mockRejectedValueOnce(new DOMException('', 'NotFoundError'))
    await f.link.connect('ble')
    expect(f.link.notice.value).toMatch(/未选择/)
    const opening = f.link.connect('ble')
    f.link.disconnect()
    await opening
    expect(f.getPrimaryService).not.toHaveBeenCalled()
  })

  it('does not claim connection for a wrong service or a malformed diagnostic', async () => {
    const f = fake()
    f.getPrimaryService.mockRejectedValueOnce(new DOMException('', 'NotFoundError'))
    await f.link.connect('ble')
    expect(f.link.notice.value).toMatch(/服务/)
    f.readValue.mockResolvedValueOnce(new DataView(new ArrayBuffer(20)))
    await f.link.connect('ble')
    expect(f.link.stage.value).toBe('closed')
    expect(f.link.samples.value[0]?.result).toBeUndefined()
    expect(f.disconnect).toHaveBeenCalledTimes(2)
  })

  it('limits consecutive tests and ignores overlapping commands', async () => {
    vi.useFakeTimers()
    const f = fake()
    await f.link.connect('ble')
    const batch = f.link.sample(true)
    await f.link.sample()
    await f.link.connect('demo')
    await vi.advanceTimersByTimeAsync(12000)
    await batch
    expect(f.readValue).toHaveBeenCalledTimes(11)
    expect(f.link.source.value).toBe('ble')
    expect(f.link.batching.value).toBe(false)
    for (let i = 0; i < 60; i++) await f.link.sample()
    expect(f.link.samples.value).toHaveLength(60)
    expect(sampleCsv('ble', f.link.samples.value).split('\r\n')).toHaveLength(61)
  })

  it('stops between reads without disconnecting, then cleans up when the watch leaves', async () => {
    vi.useFakeTimers()
    const f = fake()
    await f.link.connect('ble')
    const batch = f.link.sample(true)
    await vi.advanceTimersByTimeAsync(200)
    f.link.stop()
    await batch
    expect(f.link.stage.value).toBe('ready')
    f.device.dispatchEvent(new Event('gattserverdisconnected'))
    await vi.advanceTimersByTimeAsync(15000)
    expect(f.link.stage.value).toBe('closed')
    expect(f.readValue).toHaveBeenCalledTimes(2)
  })

  it('times out a stalled read and discards its result after reconnection', async () => {
    vi.useFakeTimers()
    const f = fake()
    await f.link.connect('ble')
    let finish!: (view: ReturnType<typeof value>) => void
    f.readValue.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    const reading = f.link.sample(true)
    await vi.advanceTimersByTimeAsync(5100)
    await reading
    expect(f.link.notice.value).toMatch(/超时/)
    expect(sampleCsv('ble', f.link.samples.value)).toContain('failed')
    await f.link.connect('ble')
    finish(value())
    await vi.advanceTimersByTimeAsync(0)
    expect(f.link.samples.value).toHaveLength(1)
    expect(f.link.stage.value).toBe('ready')
  })

  it('closes a late connection when service discovery times out', async () => {
    vi.useFakeTimers()
    const f = fake()
    let finish!: () => void
    f.device.gatt.connect = async function () {
      await new Promise<void>(resolve => { finish = resolve })
      return this
    }
    const pending = f.link.connect('ble')
    await vi.advanceTimersByTimeAsync(12100)
    await pending
    expect(f.link.stage.value).toBe('closed')
    expect(f.link.notice.value).toMatch(/超时/)
    finish()
    await vi.advanceTimersByTimeAsync(0)
    expect(f.disconnect).toHaveBeenCalledTimes(2)
    expect(f.getPrimaryService).not.toHaveBeenCalled()
  })

  it('does not apply a disconnected read to a new demo session', async () => {
    vi.useFakeTimers()
    const f = fake()
    await f.link.connect('ble')
    let finish!: (view: ReturnType<typeof value>) => void
    f.readValue.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    const pending = f.link.sample(true)
    f.device.dispatchEvent(new Event('gattserverdisconnected'))
    expect(f.link.samples.value[1]?.result).toBeUndefined()
    const demo = f.link.connect('demo')
    finish(value())
    await vi.advanceTimersByTimeAsync(100)
    await Promise.all([pending, demo])
    expect(f.link.samples.value).toHaveLength(1)
    expect(f.link.samples.value[0]?.result?.value).toBe(1)
    expect(f.link.source.value).toBe('demo')
  })
})
