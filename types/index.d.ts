/** Token counts in the order the API reports them: input, output, cache read, cache write. */
export type Quad = [number, number, number, number]

/**
 * One local day of usage: a session's whole usage under the day it started,
 * as /stats files it, but each reply counted once where /stats counts every
 * saved line of it.
 */
export type Day = {
  /** Tokens. */
  t: Quad
  /** Messages, as /stats counts them. */
  msgs: number
  /** Sessions started that day. */
  sess: number
  /** Sessions started by local hour, "0" to "23". */
  h: Record<string, number>
  /** Tokens by model. */
  m: Record<string, Quad>
  /** Estimated USD at Anthropic API list prices. */
  c: number
  /** Estimated USD by model. */
  mc: Record<string, number>
  /**
   * 1 when 2% or more of the day comes from ~/.claude/stats-cache.json
   * because its transcripts are gone: that part is counted as /stats counts
   * it, every saved line of a reply.
   */
  x?: 1
  /**
   * Transcript tokens by feature (Chats, Subagents, Scheduled), project and
   * surface: shares of the day, as the cache file keeps no such split. Absent
   * on days whose transcripts are gone.
   */
  f?: Record<string, number>
  p?: Record<string, number>
  s?: Record<string, number>
  /** Tool calls by tool; MCP tools grouped by server. */
  tl?: Record<string, number>
  /** Claude's replies by model. */
  r?: Record<string, number>
}

/**
 * One prompt of a chat: a message a person typed (or a scheduled run) and
 * everything up to the next one, its subagents included. Each reply counted once.
 */
export type Prompt = {
  /** The first words typed, or the slash command run. */
  text: string
  /** "h": typed by a person; "s": a scheduled run. */
  kind: 'h' | 's'
  /** Local start time, YYYY-MM-DDTHH:MM:SS. */
  at: string
  /** From the prompt to its last line, subagents included. */
  ms: number
  tokens: number
  cost: number
  subagents: number
}

/**
 * One chat: a main session with its subagents, filed under the day it
 * started. Its figures count each reply once.
 */
export type Chat = {
  id: string
  title: string
  project: string
  surface: string
  day: string
  /** Local times of the first and last line, YYYY-MM-DDTHH:MM:SS. */
  start?: string
  end?: string
  /** The model with the most tokens. */
  model: string
  tokens: number
  cost: number
  subagents: number
  /** The subagents' share of `cost`. */
  subCost?: number
  msgs: number
  promptCount?: number
  /** Kept for the chats of the last 31 days only. */
  prompts?: Prompt[]
}

export type Meta = {
  /** Local date of the first session, YYYY-MM-DD. */
  firstDay: string | null
  /** ISO time of the first session. */
  firstSessionAt: string | null
  longestSessionMs: number
  /** Sessions started by local hour, all time. */
  hours: Record<string, number>
  /** The last day ~/.claude/stats-cache.json covers; later days come from transcripts. */
  statsThrough: string
}

export type Usage = {
  /** Local date the figures were summed on, YYYY-MM-DD. */
  today: string
  meta: Meta
  days: Record<string, Day>
  /** Every chat of the last 31 days and the largest before them, largest first. */
  chats: Chat[]
  /** Epoch ms of the refresh. */
  updatedAt: number
}

export type Status = { isLoading: boolean; error: string | null }
export type Tab = 'overview' | 'models' | 'sessions' | 'here' | 'analytics'
export type SessionSort = 'recent' | 'cost'
export type Breakdown = 'feature' | 'model' | 'project' | 'surface'
export type Range = 'all' | '30d' | '7d'

declare module 'claude-code' {
  interface PluginState {
    'token-usage': {
      usage: Shaped<Usage | null>
      status: Status
      tab: Tab
      range: Range
      breakdown: Breakdown
      /** The project whose chats are open in Top projects. */
      openProject: string | null
      /** How many rows Top projects shows. */
      projectRows: number
      /** The Sessions tab's order. */
      sessionSort: SessionSort
      /** How many sessions the Sessions tab shows. */
      sessionRows: number
      /** The session whose prompts are open. */
      openSession: string | null
      /** How many prompts the open session shows. */
      promptRows: number
    }
  }
}
