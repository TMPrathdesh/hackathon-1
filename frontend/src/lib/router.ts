import { useEffect, useState } from 'react'
import type { Connection, InputMode, PlanQuery, Route } from '../types/solar'

export function planQueryToSearch(q: PlanQuery): string {
  const p = new URLSearchParams({
    city: q.city,
    mode: q.mode,
    amount: String(q.amount),
    load: String(q.load),
    connection: q.connection,
    phase: q.phase,
  })
  if (q.roof) p.set('roof', String(q.roof))
  if (q.size) p.set('size', String(q.size))
  return p.toString()
}

function parsePlanQuery(search: string): PlanQuery | null {
  const p = new URLSearchParams(search)
  const amount = Number(p.get('amount'))
  const load = Number(p.get('load'))
  const city = p.get('city')
  if (!city || !Number.isFinite(amount) || amount <= 0 || !Number.isFinite(load) || load <= 0) return null
  const mode: InputMode = p.get('mode') === 'units' ? 'units' : 'bill'
  const connection: Connection = p.get('connection') === 'Commercial' ? 'Commercial' : 'Domestic'
  const roof = Number(p.get('roof'))
  const size = Number(p.get('size'))
  return {
    city,
    mode,
    amount,
    load,
    connection,
    phase: p.get('phase') === '3-Phase' ? '3-Phase' : '1-Phase',
    ...(roof > 0 ? { roof } : {}),
    ...(size > 0 ? { size } : {}),
  }
}

export function parseHash(hash: string): Route {
  const clean = hash.replace(/^#\/?/, '')
  const [path, search = ''] = clean.split('?')
  switch (path) {
    case 'plan': {
      const query = parsePlanQuery(search)
      return query ? { name: 'plan', query } : { name: 'home' }
    }
    case 'apply':
      return { name: 'apply' }
    case 'discom':
      return { name: 'discom' }
    case 'method':
      return { name: 'method' }
    default:
      return { name: 'home' }
  }
}

export function hrefFor(route: Route): string {
  if (route.name === 'plan') return `#/plan?${planQueryToSearch(route.query)}`
  if (route.name === 'home') return '#/'
  return `#/${route.name}`
}

export function navigate(route: Route): void {
  const next = hrefFor(route)
  if (window.location.hash !== next) window.location.hash = next
}

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash))
  useEffect(() => {
    const onChange = () => {
      const next = parseHash(window.location.hash)
      setRoute((prev) => {
        // Only jump to the top when moving to a different page, not when a plan's size changes
        if (prev.name !== next.name) window.scrollTo({ top: 0 })
        return next
      })
    }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return route
}
