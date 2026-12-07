import {useEffect, useId, useState} from 'react'

export default function Pagination({page, data, loading, onChange}) {
  const [target, setTarget] = useState(String(page))
  const id = useId()
  useEffect(() => setTarget(String(page)), [page, data?.market, data?.query])
  const totalPages = data?.totalPages
  const valid = /^\d+$/.test(target) && Number(target) >= 1 && Number(target) <= totalPages
  function jump(event) {
    event.preventDefault()
    if (!loading && valid) onChange(Number(target))
  }
  return <div className="toolbar pager">
    <button disabled={page <= 1 || loading} onClick={() => onChange(page - 1)}>이전</button>
    <span>{data?.total === 0 ? 0 : page} / {totalPages ?? '—'}페이지 · 전체 {data?.total?.toLocaleString() ?? '—'}종목</span>
    <button disabled={!data?.hasNext || loading} onClick={() => onChange(page + 1)}>다음</button>
    <form className="toolbar" onSubmit={jump}>
      <label htmlFor={id}>페이지 이동</label>
      <input id={id} type="number" min="1" max={totalPages || 1} step="1" required inputMode="numeric" style={{width: '6rem'}} value={target} onChange={event => setTarget(event.target.value)} disabled={loading || !totalPages}/>
      <button type="submit" disabled={loading || !valid}>이동</button>
    </form>
  </div>
}
