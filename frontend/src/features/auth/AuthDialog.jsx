import {useEffect, useRef, useState} from 'react'
import Dialog from '../../components/Dialog'
import {api} from '../../api/client'

const titles = {login: '로그인', register: '회원가입', 'find-id': '아이디 찾기', reset: '비밀번호 찾기'}

export default function AuthDialog({onClose, onAuthenticated}) {
  const [mode, setMode] = useState('login')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [challengeId, setChallengeId] = useState('')
  const [retryAt, setRetryAt] = useState(0)
  const [seconds, setSeconds] = useState(0)
  const form = useRef(null)
  const registering = mode === 'register'
  const verifying = registering || mode === 'reset'
  useEffect(() => {
    const tick = () => setSeconds(Math.max(0, Math.ceil((retryAt - Date.now()) / 1000)))
    tick()
    const timer = setInterval(tick, 1000)
    return () => clearInterval(timer)
  }, [retryAt])
  function changeMode(next) {
    setMode(next); setError(''); setMessage(''); setChallengeId('')
  }
  function identityChanged(event) {
    if (['name', 'phone', 'email', 'username'].includes(event.target.name)) {
      setChallengeId(''); setMessage('')
    }
  }
  async function sendCode() {
    const names = registering ? ['email'] : ['name', 'phone', 'username', 'email']
    for (const name of names) if (!form.current.elements.namedItem(name).reportValidity()) return
    const fields = Object.fromEntries(new FormData(form.current))
    const body = Object.fromEntries(names.map(name => [name, fields[name]]))
    setBusy(true); setError(''); setMessage(''); setChallengeId('')
    try {
      const result = await api('/auth/email-code', {...body, purpose: mode})
      setChallengeId(result.challengeId); setRetryAt(Date.now() + result.retryAfter * 1000)
      setMessage(`${result.message} 인증번호는 10분 동안 유효합니다.`)
    } catch (error) {setError(error.message)} finally {setBusy(false)}
  }
  async function submit(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    if (verifying && body.password !== body.passwordConfirm) {setError('비밀번호 확인이 일치하지 않습니다.'); return}
    if (verifying && !challengeId) {setError('입력한 정보로 이메일 인증번호를 먼저 요청하세요.'); return}
    setBusy(true); setError(''); setMessage('')
    try {
      const result = await api(`/auth/${mode === 'reset' ? 'reset-password' : mode}`, verifying ? {...body, challengeId} : body)
      if (mode === 'login' || registering) {onAuthenticated(result.user); onClose()}
      else {
        if (mode === 'reset') changeMode('login')
        setMessage(result.message)
      }
    } catch (error) {setError(error.message)} finally {setBusy(false)}
  }
  return <Dialog title={titles[mode]} onClose={onClose}>
    <p className="muted">{mode === 'find-id' ? '가입할 때 입력한 이름·전화번호·이메일이 일치하면 해당 이메일로 아이디를 보내드립니다.' : mode === 'reset' ? '가입 정보와 이메일 인증번호를 확인한 뒤 새 비밀번호로 변경합니다. 기존 로그인은 모두 해제됩니다.' : registering ? '이메일 인증을 완료하면 관심종목과 커뮤니티를 이용할 수 있습니다.' : '계정에 로그인하세요.'}</p>
    <form ref={form} key={mode} onSubmit={submit} onChange={identityChanged} className="auth-form">
      <fieldset disabled={busy} style={{border: 0, padding: 0, margin: 0, minWidth: 0, display: 'grid', gap: '12px'}}>
        {mode !== 'login' && <label>이름<input name="name" autoComplete="name" required maxLength={50} /></label>}
        {mode !== 'find-id' && <label>아이디<input name="username" autoComplete="username" required minLength={4} maxLength={24} pattern="[A-Za-z0-9_]+" placeholder="영문·숫자·밑줄 4~24자" /></label>}
        {mode !== 'login' && <>
          <label>전화번호<input name="phone" type="tel" autoComplete="tel" required maxLength={24} placeholder="010-1234-5678" /></label>
          <label>이메일<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
        </>}
        {verifying && <>
          <button type="button" onClick={sendCode} disabled={seconds > 0}>{seconds > 0 ? `${seconds}초 후 재발송 가능` : challengeId ? '인증번호 다시 받기' : '이메일 인증번호 받기'}</button>
          <label>이메일 인증번호<input name="code" inputMode="numeric" autoComplete="one-time-code" required pattern="[0-9]{6}" maxLength={6} placeholder="이메일로 받은 숫자 6자리" /></label>
          <small className="muted">10분 이내 입력 · 5회 오류 시 새 인증번호 요청 · 정보 변경 시 재인증</small>
        </>}
        {mode !== 'find-id' && <label>{mode === 'reset' ? '새 비밀번호' : '비밀번호'}<input name="password" type="password" autoComplete={verifying ? 'new-password' : 'current-password'} required minLength={verifying ? 10 : 1} maxLength={128} placeholder={verifying ? '영문 + 숫자, 10자 이상' : '비밀번호'} /></label>}
        {verifying && <label>비밀번호 확인<input name="passwordConfirm" type="password" autoComplete="new-password" required maxLength={128} /></label>}
        {error && <p className="error" role="alert">{error}</p>}
        {message && <p role="status">{message}</p>}
        <button className="primary">{busy ? '처리 중…' : {login: '로그인', register: '인증하고 가입하기', 'find-id': '이메일로 아이디 받기', reset: '인증하고 비밀번호 변경'}[mode]}</button>
      </fieldset>
    </form>
    <nav aria-label="계정 도움말" style={{display: 'flex', flexWrap: 'wrap', gap: '12px'}}>
      {Object.entries(titles).filter(([key]) => key !== mode).map(([key, title]) => <button key={key} type="button" className="text-button" disabled={busy} onClick={() => changeMode(key)}>{title}</button>)}
    </nav>
  </Dialog>
}
