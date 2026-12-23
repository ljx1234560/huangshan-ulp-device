import { afterEach, describe, expect, it, vi } from 'vitest'
import { parseLive } from './liveFrame'
import { useWatchLink } from './useWatchLink'
import { watchName } from './watchGatt'

function frame() {
  return new DataView(new Uint8Array([
    88, 1, 0x37, 254, 255, 0x78, 0x56, 0x34, 0x12, 0xa0, 15, 2, 1, 1, 0, 1, 0, 2, 1, 2, 0, 99,
  ]).buffer, 1, 20)
}

function fixture() {
  const live = vi.fn(async () => frame())
  const diagnostic = vi.fn(async () => new DataView(new ArrayBuffer(4)))
  const service = {
    async getCharacteristic(uuid: string) {
      if (uuid.startsWith('02000000-')) return { readValue: diagnostic }
      if (uuid.startsWith('04000000-')) return { readValue: live }
      throw new Error('unexpected characteristic')
    },
  }
  const gatt = {
    async connect() { return this },
    disconnect: vi.fn(),
    async getPrimaryService(uuid: string) {
      if (!uuid.startsWith('01000000-')) throw new DOMException('absent', 'NotFoundError')
      return service
    },
  }
  const device = Object.assign(new EventTarget(), { name: watchName, gatt })
  const getDevices = vi.fn(async () => [device])
  const requestDevice = vi.fn(async () => device)
  const link = useWatchLink({ getDevices, requestDevice }, true)
  return { link, device, live, diagnostic, getDevices, requestDevice }
}

afterEach(() => vi.useRealTimers())

describe('watch telemetry', () => {
  it('decodes the firmware vector, separates absent data from zero and rejects invalid packets', () => {
    expect(parseLive(frame())).toMatchObject({
      steps: 0x12345678, activity: 3, sequence: 254, millivolts: 4000, battery: undefined,
      pet: { level: 258, exp: 65537, target: 131330 },
    })
    const blank = frame()
    blank.setUint8(1, 0)
    expect(parseLive(blank)).toMatchObject({ steps: undefined, activity: 0, millivolts: undefined, pet: undefined })
    blank.setUint8(1, 1)
    blank.setUint8(3, 0)
    blank.setUint32(4, 0)
    expect(parseLive(blank)).toMatchObject({ steps: 0, battery: 0 })
    for (const [offset, bad] of [[0, 2], [1, 8], [1, 65], [3, 101]] as const) {
      const test = frame()
      test.setUint8(offset, bad)
      expect(() => parseLive(test)).toThrow(RangeError)
    }
    expect(() => parseLive(new DataView(new ArrayBuffer(19)))).toThrow(RangeError)
  })

  it('reuses only one matching permission without scanning and detects a frozen sampler', async () => {
    vi.useFakeTimers()
    const f = fixture()
    f.getDevices.mockResolvedValueOnce([]).mockResolvedValueOnce([f.device, f.device])
    for (let i = 0; i < 2; i++) {
      await f.link.connect('ble', true)
      expect(f.link.stage.value).toBe('closed')
    }
    await f.link.connect('ble', true)
    await vi.advanceTimersByTimeAsync(4200)
    expect(f.requestDevice).not.toHaveBeenCalled()
    expect(f.live).toHaveBeenCalledTimes(5)
    expect(f.link.points.value).toHaveLength(1)
    expect(f.link.liveNotice.value).toContain('未更新')
    const next = frame()
    next.setUint8(2, 0)
    f.live.mockResolvedValueOnce(next)
    await vi.advanceTimersByTimeAsync(1000)
    expect(f.link.points.value).toHaveLength(2)
    expect(f.link.liveNotice.value).toBe('')
    f.link.pauseLive()
    await vi.advanceTimersByTimeAsync(3000)
    expect(f.live).toHaveBeenCalledTimes(6)
    f.link.resumeLive()
    f.device.dispatchEvent(new Event('gattserverdisconnected'))
    await vi.advanceTimersByTimeAsync(2000)
    expect(f.live).toHaveBeenCalledTimes(7)
    expect(f.link.points.value).toHaveLength(2)
  })

  it('waits for live reads before diagnostics and closes on timeout', async () => {
    vi.useFakeTimers()
    const f = fixture()
    f.live.mockImplementationOnce(() => new Promise(() => {}))
    await f.link.connect('ble')
    const diag = f.link.sample()
    await vi.advanceTimersByTimeAsync(6000)
    await diag
    expect(f.diagnostic).toHaveBeenCalledOnce()
    expect(f.live).toHaveBeenCalledOnce()
    expect(f.link.stage.value).toBe('closed')
    expect(f.link.notice.value).toContain('超时')
  })

  it('keeps samples separated and bounded across sessions', async () => {
    vi.useFakeTimers()
    const f = fixture()
    const demo = f.link.connect('demo')
    await vi.advanceTimersByTimeAsync(65000)
    await demo
    expect(f.link.points.value).toHaveLength(60)
    f.link.disconnect()
    await f.link.connect('ble')
    await vi.advanceTimersByTimeAsync(10)
    expect(f.link.points.value).toHaveLength(1)
    expect(f.link.points.value[0]?.battery).toBeUndefined()
    f.link.disconnect()
  })
})
