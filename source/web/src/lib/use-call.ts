import { useCallback, useEffect, useRef, useState } from "react"
import { call } from "./bridge"

/** Load one bridge call: only data for the current arguments can be shown. */
export function useCall<T>(name: string, ...args: unknown[]) {
  const key = JSON.stringify(args)
  const scope = JSON.stringify([name, key])
  const [state, setState] = useState<{ scope: string; data?: T; error?: Error; loading: boolean }>({ scope, loading: true })
  const generation = useRef(0)
  const load = useCallback(() => {
    const request = ++generation.current
    setState(s => ({ scope, data: s.scope === scope ? s.data : undefined, error: undefined, loading: true }))
    call<T>(name, ...(JSON.parse(key) as unknown[]))
      .then(data => { if (request === generation.current) setState({ scope, data, loading: false }) })
      .catch((error: Error) => { if (request === generation.current) setState({ scope, error, loading: false }) })
  }, [name, key, scope])
  useEffect(() => {
    load()
    return () => { generation.current++ }
  }, [load])
  return state.scope === scope ? { data: state.data, error: state.error, loading: state.loading, reload: load }
    : { data: undefined, error: undefined, loading: true, reload: load }
}
