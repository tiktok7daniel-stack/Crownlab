import { useCallback, useEffect, useRef, useState } from "react"
import { call } from "./bridge"

/** Load one bridge call: data, error, loading, and reload(). Args are compared by value. */
export function useCall<T>(name: string, ...args: unknown[]) {
  const key = JSON.stringify(args)
  const [state, setState] = useState<{ data?: T; error?: Error; loading: boolean }>({ loading: true })
  const generation = useRef(0)
  const load = useCallback(() => {
    const request = ++generation.current
    setState((s) => ({ ...s, error: undefined, loading: true }))
    call<T>(name, ...(JSON.parse(key) as unknown[]))
      .then((data) => { if (request === generation.current) setState({ data, loading: false }) })
      .catch((error: Error) => { if (request === generation.current) setState({ error, loading: false }) })
  }, [name, key])
  useEffect(() => {
    load()
    return () => { generation.current++ }
  }, [load])
  return { ...state, reload: load }
}
