import {useEffect, useState} from 'react'
import {api} from '../api/client'

export function useResource(path, interval = 60000, revision = 0) {
  const [state, setState] = useState({data: null, loading: true, error: ''})
  useEffect(() => {
    let controller, timer, stopped = false, failures = 0
    setState({data: null, loading: Boolean(path), error: ''})
    if (!path) return
    async function load() {
      if (stopped || document.hidden) return
      const request = new AbortController()
      controller = request
      try {
        const data = await api(path, undefined, request.signal)
        if (!stopped && !request.signal.aborted) {
          failures = 0
          setState({data, loading: false, error: ''})
        }
      } catch (error) {
        if (!stopped && !request.signal.aborted) {
          failures++
          setState({data: null, loading: false, error: error.message})
        }
      } finally {
        if (interval && !stopped && !request.signal.aborted && !document.hidden) timer = setTimeout(load, Math.min(interval * 2 ** failures, Math.max(interval, 300000)))
      }
    }
    function visibility() {
      clearTimeout(timer)
      controller?.abort()
      if (!document.hidden) load()
    }
    document.addEventListener('visibilitychange', visibility)
    load()
    return () => {stopped = true; controller?.abort(); clearTimeout(timer); document.removeEventListener('visibilitychange', visibility)}
  }, [path, interval, revision])
  return state
}
