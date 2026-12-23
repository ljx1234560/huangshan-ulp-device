export const activities = ['未知', '静止', '轻活动', '行走'] as const
export interface LivePoint {
  time: number
  sequence: number
  steps?: number
  millivolts?: number
  battery?: number
  activity: number
  pet?: { level: number; exp: number; target: number }
}

// One unfragmented read, matching src/services/live_frame.h. Missing != 0.
export function parseLive(view: DataView): LivePoint {
  if (view.byteLength !== 20 || view.getUint8(0) !== 1) throw new RangeError('快照版本或长度不匹配')
  const flags = view.getUint8(1)
  const battery = view.getUint8(3)
  const activity = flags >> 4
  const millivolts = flags & 2 ? view.getUint16(8, true) : undefined
  const pet = flags & 4 ? {
    level: view.getUint16(10, true), exp: view.getUint32(12, true), target: view.getUint32(16, true),
  } : undefined
  if (flags & 8 || activity >= activities.length || (battery > 100 && battery !== 255)
      || (millivolts !== undefined && (millivolts < 1000 || millivolts > 4700))
      || (pet && (!pet.level || !pet.target))) throw new RangeError('快照字段异常')
  return {
    time: Date.now(), sequence: view.getUint8(2), activity, pet, millivolts,
    steps: flags & 1 ? view.getUint32(4, true) : undefined,
    battery: battery === 255 ? undefined : battery,
  }
}
