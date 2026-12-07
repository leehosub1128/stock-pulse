export async function api(path, body, signal) {
  const response = await fetch(`/api${path}`, {
    credentials: 'same-origin', signal,
    ...(body !== undefined ? {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Requested-With': 'StockPulse'}, body: JSON.stringify(body)} : {}),
  })
  const data = await response.json().catch(() => {throw new Error('서버 응답을 확인하세요.')})
  if (!response.ok) throw new Error(data.error || '요청에 실패했습니다.')
  return data
}

export const number = (value) => value == null ? '—' : Number(value).toLocaleString('ko-KR', {maximumFractionDigits: 2})
export const date = (value) => {
  if (!value) return '시각 미제공'
  const parsed = new Date(typeof value === 'number' ? value * 1000 : value)
  return Number.isNaN(parsed.getTime()) ? '시각 미제공' : parsed.toLocaleString('ko-KR', {timeZone: 'Asia/Seoul'})
}
