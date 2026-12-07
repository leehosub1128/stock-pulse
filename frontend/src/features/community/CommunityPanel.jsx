import {useState} from 'react'
import {api, date} from '../../api/client'
import {useResource} from '../../hooks/useResource'
import Dialog from '../../components/Dialog'
import Feedback from '../../components/Feedback'
import RevisionComparison from './RevisionComparison'

function Compose({onClose, onSaved}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    try {const result = await api('/community/post/create', Object.fromEntries(new FormData(event.currentTarget))); onSaved(result.id)}
    catch (e) {setError(e.message)} finally {setBusy(false)}
  }
  return <Dialog title="커뮤니티 글쓰기" wide onClose={onClose}>
    <p className="muted">아이디가 작성자로 공개됩니다. 개인정보·계좌정보를 올리지 마세요.</p>
    <form className="auth-form" onSubmit={submit}>
      <label>제목<input name="title" required maxLength={120}/></label>
      <label>내용<textarea name="body" required maxLength={4000} rows={10}/></label>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" disabled={busy}>{busy ? '등록 중…' : '게시글 등록'}</button>
    </form>
  </Dialog>
}

function EditForm({item, onSaved, onCancel}) {
  const [title, setTitle] = useState(item.title || '')
  const [body, setBody] = useState(item.body)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const isPost = item.type === 'post'
  async function save(event) {
    event.preventDefault(); setBusy(true); setError('')
    try {
      await api(`/community/${item.type}/edit`, {id: String(item.id), body, ...(isPost ? {title} : {})})
      onSaved()
    } catch (e) {setError(e.message)} finally {setBusy(false)}
  }
  return <form className="auth-form" onSubmit={save} aria-label={isPost ? '게시글 수정' : '댓글 수정'}>
    <h3>{isPost ? '게시글 수정' : '댓글 수정'}</h3>
    {isPost && <label>수정할 제목<input value={title} onChange={e => setTitle(e.target.value)} required maxLength={120} disabled={busy}/></label>}
    <label>수정할 내용<textarea value={body} onChange={e => setBody(e.target.value)} required maxLength={isPost ? 4000 : 1000} rows={isPost ? 8 : 3} disabled={busy}/></label>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="toolbar"><button className="primary" disabled={busy}>{busy ? '저장 중…' : '수정 저장'}</button><button type="button" disabled={busy} onClick={onCancel}>수정 취소</button></div>
  </form>
}

function EditHistory({item, onClose, onRestored}) {
  const [page, setPage] = useState(1)
  const [comparing, setComparing] = useState(null)
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const state = useResource(`/community/${item.type}/history?id=${item.id}&page=${page}`, 0, revision)
  async function restore(version) {
    setBusy(true); setError(''); setMessage('')
    try {
      const result = await api(`/community/${item.type}/restore`, {id: String(item.id), revisionId: String(version.id), expectedSavedAt: state.data.current.savedAt})
      setMessage(result.changed ? '복원했습니다. 복원 직전 내용도 이력에 보관했습니다.' : '현재 내용과 같아 변경하지 않았습니다.')
      setComparing(null); setPage(1); setRevision(v => v + 1); onRestored()
    } catch (e) {setError(e.message)} finally {setBusy(false)}
  }
  return <section className="panel" aria-label={item.type === 'post' ? '게시글 수정 이력' : '댓글 수정 이력'}>
    <div className="section-head"><h3>{item.type === 'post' ? '게시글 수정 이력' : '댓글 수정 이력'}</h3><button onClick={onClose}>이력 닫기</button></div>
    <p className="muted">이전 내용은 작성자만 볼 수 있습니다. 이력 기능 적용 이후의 수정부터 기록됩니다. 복원하면 선택한 내용으로 바뀌며, 복원 직전 내용도 이력에 남습니다.</p>
    {error && <p className="error" role="alert">{error}</p>}
    {message && <p role="status">{message}</p>}
    <Feedback {...state}/>
    {state.data && <>
      <h4>현재 내용 · {date(state.data.current.savedAt)}</h4>
      {state.data.current.title && <strong>{state.data.current.title}</strong>}<p className="post-body">{state.data.current.body}</p>
      {!state.data.items.length && <p>저장된 수정 이력이 없습니다.</p>}
      {state.data.items.map(version => <article className="comment" key={version.id}>
        <h4>이전 내용 · {date(version.savedAt)}</h4><small>{date(version.replacedAt)}에 {version.restoredFrom ? '복원으로 교체됨' : '수정됨'}</small>
        {version.title && <p><strong>{version.title}</strong></p>}<p className="post-body">{version.body}</p>
        <button disabled={busy || state.loading} aria-expanded={comparing === version.id} onClick={() => setComparing(comparing === version.id ? null : version.id)}>{comparing === version.id ? '비교 닫기' : '현재 내용과 비교'}</button>
        {comparing === version.id && <>
          <RevisionComparison key={`${version.id}-${state.data.current.savedAt}`} stateKey={JSON.stringify([item.authorId, item.type, item.id, version.id, state.data.current.savedAt])} current={state.data.current} previous={version}/>
          <button disabled={busy || state.loading || (version.body === state.data.current.body && version.title === state.data.current.title)} onClick={() => restore(version)}>{busy ? '복원 중…' : '비교한 내용으로 복원'}</button>
        </>}
      </article>)}
      <div className="toolbar"><button disabled={page === 1 || state.loading || busy} onClick={() => setPage(p => p - 1)}>이전 이력</button><span>{page}페이지</span><button disabled={!state.data.hasNext || state.loading || busy} onClick={() => setPage(p => p + 1)}>다음 이력</button></div>
    </>}
  </section>
}

function Thread({id, user, onClose, onChanged, onLogin}) {
  const [revision, setRevision] = useState(0)
  const [page, setPage] = useState(1)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [confirm, setConfirm] = useState(null)
  const [editing, setEditing] = useState(null)
  const [history, setHistory] = useState(null)
  const state = useResource(`/community/post?id=${id}&page=${page}`, 30000, revision)
  const post = state.data?.post
  async function remove() {
    setBusy(true); setError('')
    try {
      await api(`/community/${confirm.type}/delete`, {id: String(confirm.id)})
      onChanged(); setRevision(v => v + 1)
      if (confirm.type === 'post') onClose()
      setConfirm(null)
      setHistory(null)
    } catch (e) {setError(e.message)} finally {setBusy(false)}
  }
  async function comment(event) {
    event.preventDefault()
    const form = event.currentTarget
    setBusy(true); setError('')
    try {await api('/community/comment/create', {postId: String(id), body: new FormData(form).get('body')}); form.reset(); setRevision(v => v + 1); onChanged()}
    catch (e) {setError(e.message)} finally {setBusy(false)}
  }
  return <Dialog title="커뮤니티 게시글" wide onClose={onClose}>
    <Feedback {...state}/>
    {error && <p className="error" role="alert">{error}</p>}
    {editing && <EditForm key={`${editing.type}-${editing.id}`} item={editing} onCancel={() => setEditing(null)} onSaved={() => {setEditing(null); setHistory(null); setRevision(v => v + 1); onChanged()}}/>}
    {history && !editing && user?.id === history.authorId && <EditHistory key={`${history.type}-${history.id}`} item={history} onClose={() => setHistory(null)} onRestored={() => {setConfirm(null); setRevision(v => v + 1); onChanged()}}/>}
    {post && <>
      <h2 className="post-title">{post.title}</h2><p className="muted">{post.author} · {date(post.createdAt)}{post.updatedAt && <span> · 수정됨 ({date(post.updatedAt)})</span>}</p>
      <div className="post-body">{post.body}</div>
      {user?.id === post.authorId && <div className="toolbar"><button disabled={busy || Boolean(editing)} onClick={() => {setConfirm(null); setEditing({...post, type: 'post'})}}>내 게시글 수정</button><button disabled={busy || Boolean(editing)} onClick={() => setConfirm({type: 'post', id})}>내 게시글 삭제</button></div>}
      {user?.id === post.authorId && post.updatedAt && <button onClick={() => setHistory({...post, type: 'post'})}>게시글 수정 이력</button>}
      {confirm && <div className="delete-confirm" role="alert"><p>{confirm.type === 'post' ? '이 글과 댓글을 목록에서 숨길까요?' : '이 댓글을 숨길까요?'}</p><button disabled={busy} onClick={remove}>삭제 확인</button> <button disabled={busy} onClick={() => setConfirm(null)}>취소</button></div>}
      <h3>댓글</h3>
      {!state.data.comments.length && <p className="muted">아직 댓글이 없습니다.</p>}
      {state.data.comments.map(c => <article className="comment" key={c.id}><small>{c.author} · {date(c.createdAt)}{c.updatedAt && <span> · 수정됨 ({date(c.updatedAt)})</span>}</small><p className="post-body">{c.body}</p>{user?.id === c.authorId && <div className="toolbar"><button disabled={busy || Boolean(editing)} onClick={() => {setConfirm(null); setEditing({...c, type: 'comment'})}}>내 댓글 수정</button><button disabled={busy || Boolean(editing)} onClick={() => setConfirm({type: 'comment', id: c.id})}>내 댓글 삭제</button>{c.updatedAt && <button onClick={() => setHistory({...c, type: 'comment'})}>댓글 수정 이력</button>}</div>}</article>)}
      <div className="toolbar pager"><button disabled={page === 1 || state.loading} onClick={() => setPage(p => p - 1)}>이전 댓글</button><span>{page}</span><button disabled={!state.data.hasNext || state.loading} onClick={() => setPage(p => p + 1)}>다음 댓글</button></div>
      {user ? <form className="auth-form" onSubmit={comment}><label>댓글 작성<textarea name="body" rows={3} maxLength={1000} required/></label><button disabled={busy}>댓글 등록</button></form> : <button onClick={() => {onClose(); onLogin()}}>로그인하고 댓글 쓰기</button>}
    </>}
  </Dialog>
}

export default function CommunityPanel({user, onLogin}) {
  const [query, setQuery] = useState('')
  const [draft, setDraft] = useState('')
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const [writing, setWriting] = useState(false)
  const [selected, setSelected] = useState(null)
  const state = useResource(`/community/posts?query=${encodeURIComponent(query)}&page=${page}`, 30000, revision)
  const refresh = () => setRevision(v => v + 1)
  return <section className="panel" id="community">
    <div className="section-head"><h2>주식 커뮤니티</h2><button className="primary" onClick={() => user ? setWriting(true) : onLogin()}>글쓰기</button></div>
    <p className="muted">종목 이야기와 시장 의견을 나누세요. 게시글은 작성자의 의견이며 수익을 보장하지 않습니다.</p>
    <form className="toolbar" onSubmit={event => {event.preventDefault(); setQuery(draft.trim()); setPage(1)}}><input name="query" aria-label="커뮤니티 검색" value={draft} onChange={event => setDraft(event.target.value)} maxLength={120} placeholder="제목·내용 검색"/><button>글 검색</button>{(draft || query) && <button type="button" onClick={() => {setDraft(''); setQuery(''); setPage(1)}}>검색 초기화</button>}<button type="button" onClick={refresh}>목록 새로고침</button></form>
    <Feedback {...state} empty={!state.data?.items.length && (query ? '검색 결과가 없습니다. 다른 검색어를 입력하거나 검색을 초기화하세요.' : '아직 게시글이 없습니다. 첫 이야기를 남겨보세요.')}/>
    <div className="post-list">{state.data?.items.map(p => <button className="post-item" key={p.id} onClick={() => setSelected(p.id)}><strong>{p.title}</strong><small>{p.author} · {date(p.createdAt)} · 댓글 {p.commentCount}{p.updatedAt && ' · 수정됨'}</small></button>)}</div>
    <div className="toolbar pager"><button disabled={page === 1 || state.loading} onClick={() => setPage(p => p - 1)}>이전 글</button><span>{page}</span><button disabled={!state.data?.hasNext || state.loading} onClick={() => setPage(p => p + 1)}>다음 글</button></div>
    {writing && <Compose onClose={() => setWriting(false)} onSaved={id => {setWriting(false); setSelected(id); setPage(1); setQuery(''); setDraft(''); refresh()}}/>}
    {selected && <Thread key={selected} id={selected} user={user} onClose={() => setSelected(null)} onChanged={refresh} onLogin={onLogin}/>}
  </section>
}
