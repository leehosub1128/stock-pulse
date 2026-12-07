import {useEffect, useRef} from 'react'

export default function Dialog({title, onClose, children, wide = false}) {
  const ref = useRef(null)
  useEffect(() => {
    ref.current.showModal()
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {document.body.style.overflow = previous}
  }, [])
  return <dialog ref={ref} className={wide ? 'wide' : ''} aria-label={title} onCancel={onClose} onClick={event => {if (event.target === ref.current) onClose()}}>
    <div className="dialog-head"><h2>{title}</h2><button aria-label="닫기" onClick={onClose}>×</button></div>{children}
  </dialog>
}
