// The prompt the mod submits once a compaction of the main conversation has completed (the mod's
// own, a manual /compact, or the harness's automatic one in an attended session), so the compacted
// session carries on (#1891, #2687). Pure: its one `claude-code` import is a type.

import type { SessionCompactTrigger } from 'claude-code'

/** The one definition of the resume prompt's text, as the owner agreed it (#1891); tests import it. */
export const RESUME_PROMPT =
  'Resume: this session was just compacted. Re-read your resume point (your checkpoint notes, and your charter if this session has one), then continue where you left off.'

/**
 * Whether a completed main-conversation compaction gets the resume prompt: the mod's own
 * (`plugin`) and a manual /compact always do; the harness's automatic (`auto`) one does only
 * in an attended session (`isAttended`), a headless `-p` session never gets it after `auto`; a
 * `precompute` one is no compaction of the conversation yet, and any other trigger gets none.
 * Whether the compaction happened inside the resume turn itself is not decided here: the
 * `session.compact` handler applies that exemption beside this call.
 */
export const resumesAfter = (trigger: SessionCompactTrigger, isAttended: boolean): boolean =>
  trigger === 'plugin' || trigger === 'manual' || (trigger === 'auto' && isAttended)
