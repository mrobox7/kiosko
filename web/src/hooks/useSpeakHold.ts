import { useEffect, useState } from 'react'
import type { SessionInfo } from '../types'

// The longest the ordering screen stays after the order is placed, so the agent can finish saying
// the order number before the green screen takes over.
const SPEAK_HOLD_MS = 8_000

/** Placing the order ends the chat, and swapping screens at once would cut the agent off mid-
 * sentence. While it is still speaking, `held` is the session as it was when open: keep showing the
 * ordering screen with it. `setTalking` is how that screen says it is speaking. */
export function useSpeakHold(session: SessionInfo | null) {
  const [talking, setTalking] = useState(false)
  const [open, setOpen] = useState<SessionInfo | null>(null)
  const [gaveUp, setGaveUp] = useState<string | null>(null) // the session whose hold ran out
  if (session?.status === 'open' && session !== open) setOpen(session)

  const placed = session?.status === 'placed'
  const holding = placed && talking && open !== null && gaveUp !== session.session_id
  const id = session?.session_id
  useEffect(() => {
    if (!holding || !id) return
    const timer = window.setTimeout(() => setGaveUp(id), SPEAK_HOLD_MS)
    return () => window.clearTimeout(timer)
  }, [holding, id])

  return { held: holding ? open : null, setTalking }
}
