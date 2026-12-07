export default function Feedback({loading, error, empty}) {
  if (error) return <p className="error" role="alert">{error}</p>
  if (loading) return <p className="muted" role="status">불러오는 중…</p>
  if (empty) return <p className="muted">{empty}</p>
  return null
}
