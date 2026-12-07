import {useLayoutEffect, useMemo, useRef, useState} from 'react'
import {textDiff, changeGroups} from './textDiff'
import {changeIndex, shortcutDirection} from './changeNavigation'
import {searchChanges} from './changeSearch'
import {readComparisonState, writeComparisonState, removeComparisonState} from './comparisonState'
import './revisionComparison.css'

export default function RevisionComparison({current, previous, stateKey}) {
  const [saved] = useState(() => readComparisonState(stateKey))
  const [onlyChanges, setOnlyChanges] = useState(saved?.onlyChanges ?? false)
  const [active, setActive] = useState(saved?.active ?? 0)
  const [destination, setDestination] = useState(String((saved?.active ?? 0) + 1))
  const [navigation, setNavigation] = useState(0)
  const [query, setQuery] = useState(saved?.query ?? '')
  const [scope, setScope] = useState(saved?.scope ?? 'changes')
  const [searchTarget, setSearchTarget] = useState(saved?.searchTarget ?? 'both')
  const [resultPage, setResultPage] = useState(saved?.resultPage ?? 0)
  const [selectedResult, setSelectedResult] = useState(saved?.selectedResult ?? -1)
  const [resultDestination, setResultDestination] = useState(String(Math.max(1, (saved?.selectedResult ?? -1) + 1)))
  const searchTargets = useRef([])
  const searchNavigate = useRef(Boolean(saved && saved.selectedResult >= 0 && !saved.onlyChanges))
  const targets = useRef([])
  const navigate = useRef(Boolean(saved))
  const {fields, changes} = useMemo(() => {
    const fields = []
    if (current.title !== null) fields.push({label: '제목', parts: textDiff(current.title || '', previous.title || '')})
    fields.push({label: '본문', parts: textDiff(current.body, previous.body)})
    const changes = []
    for (const field of fields) {
      field.indices = new Map()
      for (const parts of changeGroups(field.parts)) {
        const index = changes.length
        for (const part of parts) field.indices.set(part, index)
        changes.push({label: field.label, parts})
      }
    }
    return {fields, changes}
  }, [current.title, current.body, previous.title, previous.body])
  const search = useMemo(() => searchChanges(fields, query, scope, searchTarget), [fields, query, scope, searchTarget])
  const resultIndex = changeIndex(resultDestination, search.matches.length)
  useLayoutEffect(() => {
    writeComparisonState(stateKey, {query, scope, searchTarget, selectedResult, active, resultPage, onlyChanges})
  }, [stateKey, query, scope, searchTarget, selectedResult, active, resultPage, onlyChanges])
  useLayoutEffect(() => {
    if (!navigate.current) return
    navigate.current = false
    const target = searchNavigate.current ? searchTargets.current[selectedResult] : targets.current[active]
    searchNavigate.current = false
    target?.scrollIntoView({block: 'center'})
    target?.focus({preventScroll: true})
  }, [active, onlyChanges, navigation, selectedResult])
  function jump(index) {
    if (index < 0 || index >= changes.length) return
    searchNavigate.current = false; navigate.current = true; setActive(index); setDestination(String(index + 1)); setNavigation(v => v + 1)
  }
  function resetSearch() {setSelectedResult(-1); setResultDestination('1'); setResultPage(0)}
  function resetSavedState() {
    removeComparisonState(stateKey)
    navigate.current = false; searchNavigate.current = false
    setQuery(''); setScope('changes'); setSearchTarget('both'); resetSearch()
    setActive(0); setDestination('1'); setOnlyChanges(false)
  }
  function jumpResult(index) {
    const match = search.matches[index]
    if (!match) return
    if (match.changeIndex !== null) {setActive(match.changeIndex); setDestination(String(match.changeIndex + 1))}
    setOnlyChanges(false); setSelectedResult(index); setResultDestination(String(index + 1))
    setResultPage(Math.floor(index / 20))
    searchNavigate.current = true; navigate.current = true; setNavigation(v => v + 1)
  }
  const destinationIndex = changeIndex(destination, changes.length)
  function keyboard(event) {
    const direction = shortcutDirection(event)
    if (!direction || !changes.length) return
    event.preventDefault()
    jump(active + direction)
  }
  function mark(part, index, anchor = false) {
    const Tag = part.type === 'remove' ? 'del' : 'ins'
    return <Tag key={index} ref={anchor ? el => {targets.current[index] = el} : undefined} tabIndex={anchor ? -1 : undefined}
      aria-label={anchor ? `변경 ${index + 1}: ${part.type === 'remove' ? '복원 시 삭제' : '복원 시 추가'}` : undefined}
      className={active === index ? 'active-change' : ''}>{highlight(part, part.type)}</Tag>
  }
  function highlight(part, side) {
    const ranges = search.highlights[side].get(part) || []
    const pieces = []
    let offset = 0
    for (const [start, end, result, anchor] of ranges) {
      pieces.push(part.text.slice(offset, start), <mark className={`revision-search-hit ${selectedResult === result ? 'selected-result' : ''}`} key={start}
        ref={anchor ? el => {searchTargets.current[result] = el} : undefined} tabIndex={anchor ? -1 : undefined}
        aria-label={anchor ? `검색 결과 ${result + 1}: ${side === 'remove' ? '현재 내용' : '이전 내용'}` : undefined}>{part.text.slice(start, end)}</mark>)
      offset = end
    }
    pieces.push(part.text.slice(offset))
    return pieces
  }
  return <section className="revision-comparison" aria-label="복원 전 변경 사항 비교" tabIndex={0} onKeyDown={keyboard} aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown">
    <h4>복원 전 변경 사항 비교</h4>
    <p><del>빨강·취소선: 삭제</del> / <ins>초록·밑줄: 추가</ins> · 색이 없는 부분은 그대로 유지됩니다. 줄바꿈과 공백도 비교합니다.</p>
    <div className="revision-navigation toolbar" aria-label="변경 위치 이동">
      <form className="toolbar revision-search" onSubmit={event => {event.preventDefault(); jumpResult(0)}}>
        <label>검색 범위<select value={scope} onChange={event => {setScope(event.target.value); resetSearch()}}><option value="changes">변경된 부분</option><option value="all">전체 내용</option></select></label>
        <label>검색 대상<select value={searchTarget} onChange={event => {setSearchTarget(event.target.value); resetSearch()}}><option value="both">둘 다</option><option value="current">현재 내용만</option><option value="previous">이전 내용만</option></select></label>
        <label>비교 내용 검색<input type="search" value={query} maxLength={4000} onChange={event => {setQuery(event.target.value); resetSearch()}} placeholder="단어 또는 문장"/></label>
        <button disabled={!search.matches.length}>검색 위치로 이동</button>
        {query && <button type="button" onClick={() => {setQuery(''); resetSearch()}}>검색 지우기</button>}
        <button type="button" onClick={resetSavedState}>저장된 검색 상태 초기화</button>
      </form>
      {query.trim() && <div className="toolbar revision-search">
        <span role="status">{search.matches.length ? `검색 결과 ${search.matches.length}개 · 현재 ${selectedResult + 1} / ${search.matches.length}` : '선택한 범위에 검색 결과가 없습니다.'}</span>
        <button disabled={selectedResult <= 0} onClick={() => jumpResult(selectedResult - 1)}>이전 검색 결과</button>
        <button disabled={!search.matches.length || selectedResult >= search.matches.length - 1} onClick={() => jumpResult(selectedResult + 1)}>다음 검색 결과</button>
        <form className="toolbar" onSubmit={event => {event.preventDefault(); if (resultIndex !== null) jumpResult(resultIndex)}}>
          <label>검색 결과 번호<input type="number" min="1" max={search.matches.length || 1} step="1" required inputMode="numeric" value={resultDestination} disabled={!search.matches.length} onChange={event => setResultDestination(event.target.value)} style={{width: '5rem'}}/></label>
          <button disabled={resultIndex === null}>검색 결과로 이동</button>
        </form>
      </div>}
      <label><input type="checkbox" checked={onlyChanges} onChange={e => {navigate.current = true; setOnlyChanges(e.target.checked)}}/> 변경된 부분만 보기</label>
      <span role="status">{changes.length ? active + 1 : 0} / {changes.length} 변경</span>
      <button disabled={!changes.length || active === 0} onClick={() => jump(active - 1)}>이전 변경</button>
      <button disabled={!changes.length || active >= changes.length - 1} onClick={() => jump(active + 1)}>다음 변경</button>
      <form className="toolbar" onSubmit={event => {event.preventDefault(); if (destinationIndex !== null) jump(destinationIndex)}}>
        <label>변경 번호<input type="number" inputMode="numeric" min="1" max={changes.length || 1} step="1" required value={destination} disabled={!changes.length} onChange={event => setDestination(event.target.value)} style={{width: '5rem'}}/></label>
        <button disabled={destinationIndex === null}>변경으로 이동</button>
      </form>
      <small>Alt+↑ 이전 / Alt+↓ 다음 변경 · 번호·검색어 입력 후 Enter · 검색 결과로 이동하면 전체 보기가 열립니다. 같은 브라우저에서는 재실행 후에도 검색 조건과 위치를 기억합니다. 초기화는 이 비교 화면의 저장 상태만 지웁니다.</small>
    </div>
    {search.matches.length > 0 && <section className="revision-results" aria-label="검색 결과 목록">
      <h5>검색 결과 목록 · 문장을 누르면 해당 위치로 이동합니다.</h5>
      <ol start={resultPage * 20 + 1}>{search.matches.slice(resultPage * 20, (resultPage + 1) * 20).map((match, offset) => {
        const index = resultPage * 20 + offset
        return <li key={index}><button type="button" aria-current={selectedResult === index ? 'true' : undefined} onClick={() => jumpResult(index)}>
          <strong>결과 {index + 1} · {match.label} · {match.side === 'remove' ? '현재 내용' : '이전 내용'}</strong>
          <span>{match.before}<mark className="revision-search-hit">{match.hit}</mark>{match.after}</span>
        </button></li>
      })}</ol>
      {search.matches.length > 20 && <div className="toolbar"><button disabled={resultPage === 0} onClick={() => setResultPage(p => p - 1)}>이전 결과 목록</button><span>{resultPage + 1} / {Math.ceil(search.matches.length / 20)}페이지</span><button disabled={(resultPage + 1) * 20 >= search.matches.length} onClick={() => setResultPage(p => p + 1)}>다음 결과 목록</button></div>}
    </section>}
    {!changes.length && <p>현재 내용과 동일합니다. 변경된 부분이 없습니다.</p>}
    {onlyChanges ? changes.map((change, index) => <section className={`revision-change ${active === index ? 'selected-change' : ''}`} key={index}
      ref={el => {targets.current[index] = el}} tabIndex={-1} aria-label={`${change.label} 변경 ${index + 1}`}>
      <h5>{change.label} · 변경 {index + 1}</h5>
      <div className="revision-columns">
        <div><h6>현재 내용 · 복원 시 삭제 −</h6><div className="revision-text">{change.parts.filter(p => p.type === 'remove').map(p => mark(p, index))}{!change.parts.some(p => p.type === 'remove') && <span className="muted">삭제 없음</span>}</div></div>
        <div><h6>이전 내용 · 복원 시 추가 +</h6><div className="revision-text">{change.parts.filter(p => p.type === 'add').map(p => mark(p, index))}{!change.parts.some(p => p.type === 'add') && <span className="muted">추가 없음</span>}</div></div>
      </div>
    </section>) : fields.map(field => <section key={field.label} aria-label={`${field.label} 비교`}>
      <h5>{field.label}{!field.indices.size && ' · 변경 없음'}</h5>
      <div className="revision-columns">{['remove', 'add'].map(type => <div key={type}>
        <h6>{type === 'remove' ? '현재 내용 · 복원 시 삭제 −' : '선택한 이전 내용 · 복원 시 추가 +'}</h6>
        <div className="revision-text">{field.parts.filter(p => p.type === 'same' || p.type === type).map((part, position) => {
          if (part.type === 'same') return <span key={`same-${position}`}>{highlight(part, type)}</span>
          const index = field.indices.get(part)
          return mark(part, index, changes[index].parts[0] === part)
        })}</div>
      </div>)}</div>
    </section>)}
  </section>
}
