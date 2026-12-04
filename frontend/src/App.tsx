import { useCallback, useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { Chat } from "@/components/ui/chat"
import { type Message } from "@/components/ui/chat-message"

declare global {
  interface Window {
    __APP_CONFIG__?: { token: string }
  }
}

type Status = {
  has_key: boolean
  folder: string | null
  folder_ready: boolean
  model: string
}

type ChatReply = {
  reply: string
  tools: { name: string; args: Record<string, unknown> }[]
}

const SUGGESTIONS = [
  "List my folders",
  "Find all .pdf files",
  "Which files were modified recently?",
]

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      "X-App-Token": window.__APP_CONFIG__?.token ?? "",
      "Content-Type": "application/json",
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail = (data as { detail?: unknown }).detail
    throw new Error(
      typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : res.statusText
    )
  }
  return data as T
}

const inputClass =
  "w-full rounded-md border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-ring"

function Setup({ status, onChanged }: { status: Status; onChanged: () => void }) {
  const [key, setKey] = useState("")
  const [folder, setFolder] = useState(status.folder ?? "")
  const [msg, setMsg] = useState("")
  const [busy, setBusy] = useState(false)

  async function saveKey() {
    setBusy(true)
    try {
      await api("/api/key", { api_key: key })
      setKey("")
      setMsg("Key saved.")
      onChanged()
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e))
    }
    setBusy(false)
  }

  async function saveFolder() {
    setBusy(true)
    setMsg("Starting...")
    try {
      await api("/api/folder", { path: folder })
      setMsg("Folder set.")
      onChanged()
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e))
    }
    setBusy(false)
  }

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-4 p-6">
      <h2 className="text-lg font-semibold">Setup</h2>

      <div className="flex flex-col gap-2">
        <label className="text-sm font-medium">
          Gemini API key {status.has_key && "(saved)"}
        </label>
        <input
          type="password"
          className={inputClass}
          placeholder="Paste a key from aistudio.google.com/apikey"
          value={key}
          onChange={(e) => setKey(e.target.value)}
        />
        <Button onClick={saveKey} disabled={busy || !key.trim()}>
          Save key
        </Button>
        <p className="text-xs text-muted-foreground">
          Stored in Windows Credential Manager on this computer.
        </p>
      </div>

      <div className="flex flex-col gap-2">
        <label className="text-sm font-medium">Folder to explore</label>
        <input
          className={inputClass}
          placeholder="C:\Users\you\Documents"
          value={folder}
          onChange={(e) => setFolder(e.target.value)}
        />
        <Button onClick={saveFolder} disabled={busy || !folder.trim()}>
          Use this folder
        </Button>
      </div>

      {msg && <p className="text-sm text-muted-foreground">{msg}</p>}
    </div>
  )
}

export default function App() {
  const [status, setStatus] = useState<Status | null>(null)
  const [loadError, setLoadError] = useState("")
  const [showSettings, setShowSettings] = useState(false)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState("")
  const [isGenerating, setIsGenerating] = useState(false)

  const refresh = useCallback(async () => {
    try {
      setStatus(await api<Status>("/api/status"))
      setLoadError("")
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e))
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const send = useCallback(
    async (text: string) => {
      const trimmed = text.trim()
      if (!trimmed || isGenerating) return

      setMessages((m) => [
        ...m,
        { id: crypto.randomUUID(), role: "user", content: trimmed },
      ])
      setInput("")
      setIsGenerating(true)

      let reply: string
      try {
        const r = await api<ChatReply>("/api/chat", { message: trimmed })
        reply = r.reply || "(no reply)"
        if (r.tools.length > 0) {
          const names = [...new Set(r.tools.map((t) => t.name))].join(", ")
          reply += `\n\n*Used tools: ${names}*`
        }
      } catch (e) {
        reply = `Error: ${e instanceof Error ? e.message : String(e)}`
      }

      setMessages((m) => [
        ...m,
        { id: crypto.randomUUID(), role: "assistant", content: reply },
      ])
      setIsGenerating(false)
    },
    [isGenerating]
  )

  async function newChat() {
    try {
      await api("/api/reset", {})
    } catch {
      // ignore: the UI clears either way
    }
    setMessages([])
  }

  if (loadError) {
    return <div className="p-6 text-sm">Could not reach the app: {loadError}</div>
  }
  if (!status) {
    return <div className="p-6 text-sm text-muted-foreground">Loading...</div>
  }

  const needsSetup = !status.has_key || !status.folder_ready
  const showSetup = needsSetup || showSettings

  return (
    <div className="mx-auto flex h-screen w-full max-w-3xl flex-col">
      <header className="flex items-center gap-2 border-b px-4 py-3">
        <strong>Folio</strong>
        <span className="flex-1 truncate text-xs text-muted-foreground">
          {status.folder ?? "No folder chosen"}
        </span>
        {!needsSetup && (
          <Button variant="outline" size="sm" onClick={() => setShowSettings((s) => !s)}>
            {showSettings ? "Back to chat" : "Settings"}
          </Button>
        )}
        <Button variant="outline" size="sm" onClick={newChat}>
          New chat
        </Button>
      </header>

      {showSetup ? (
        <Setup status={status} onChanged={refresh} />
      ) : (
        <div className="min-h-0 flex-1 p-3">
          <Chat
            className="h-full"
            messages={messages}
            input={input}
            handleInputChange={(e) => setInput(e.target.value)}
            handleSubmit={(e) => {
              e?.preventDefault?.()
              void send(input)
            }}
            isGenerating={isGenerating}
            append={(m) => void send(m.content)}
            suggestions={SUGGESTIONS}
          />
        </div>
      )}
    </div>
  )
}