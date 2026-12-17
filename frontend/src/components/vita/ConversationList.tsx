import * as React from "react"
import { MessageSquare, MoreHorizontal, Pencil, Plus, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import type { Conversation } from "@/lib/types"
import { cn } from "@/lib/utils"

export function ConversationList({ items, activeId, memory, retentionDays, onSelect, onNew, onRename, onDelete,
  onDeleteAll, loading }: {
  items: Conversation[]; activeId: string | null; memory: boolean; retentionDays: number; loading: boolean
  onSelect: (id: string) => void; onNew: () => void; onRename: (id: string, title: string) => void
  onDelete: (id: string) => void; onDeleteAll: () => void
}) {
  const [renaming, setRenaming] = React.useState<Conversation | null>(null)
  const [title, setTitle] = React.useState("")
  const [confirm, setConfirm] = React.useState<{ id: string | null } | null>(null)
  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="p-3">
        <Button className="min-h-11 w-full justify-start gap-2" onClick={onNew}><Plus aria-hidden="true" />New chat</Button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-3 pb-3">
        <h2 className="px-1 pb-2 text-xs font-semibold tracking-wide text-muted-foreground uppercase">History</h2>
        {!memory ? (
          <p className="rounded-lg bg-muted p-3 text-xs text-muted-foreground">
            Conversations are not saved. To keep them, turn on <a className="font-medium text-primary underline"
              href="/settings">“Save my VITA conversations”</a> in Settings.</p>
        ) : loading ? (
          <p className="px-1 text-xs text-muted-foreground">Loading…</p>
        ) : items.length === 0 ? (
          <p className="px-1 text-xs text-muted-foreground">No saved conversations yet.</p>
        ) : (
          <ul className="flex flex-col gap-1" aria-label="Saved conversations">
            {items.map((c) => (
              <li key={c.id} className={cn("group flex items-center rounded-lg", c.id === activeId && "bg-accent")}>
                <button type="button" onClick={() => onSelect(c.id)} aria-current={c.id === activeId ? "true" : undefined}
                  className="flex min-h-11 min-w-0 flex-1 items-center gap-2 rounded-lg px-2 text-left text-sm hover:bg-accent">
                  <MessageSquare className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                  <span className="truncate">{c.title}</span>
                </button>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="ghost" size="icon" className="size-11 shrink-0" aria-label={`Options for ${c.title}`}>
                      <MoreHorizontal aria-hidden="true" /></Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem onSelect={() => { setTitle(c.title); setRenaming(c) }}>
                      <Pencil aria-hidden="true" />Rename</DropdownMenuItem>
                    <DropdownMenuItem variant="destructive" onSelect={() => setConfirm({ id: c.id })}>
                      <Trash2 aria-hidden="true" />Delete</DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </li>
            ))}
          </ul>
        )}
      </div>
      {memory && (
        <div className="border-t p-3 text-xs text-muted-foreground">
          <p>Saved conversations are encrypted and deleted {retentionDays} days after their last message.</p>
          {items.length > 0 && <Button variant="ghost" size="sm" className="mt-1 min-h-9 px-1 text-muted-foreground"
            onClick={() => setConfirm({ id: null })}><Trash2 aria-hidden="true" />Delete all conversations</Button>}
        </div>
      )}

      <Dialog open={!!renaming} onOpenChange={(o) => !o && setRenaming(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Rename conversation</DialogTitle>
            <DialogDescription>The title is stored encrypted with the conversation.</DialogDescription></DialogHeader>
          <form onSubmit={(e) => {
            e.preventDefault()
            if (renaming && title.trim()) onRename(renaming.id, title.trim())
            setRenaming(null)
          }}>
            <Label htmlFor="conv-title">Title</Label>
            <Input id="conv-title" className="mt-1" value={title} maxLength={80} onChange={(e) => setTitle(e.target.value)} />
            <DialogFooter className="mt-4">
              <DialogClose asChild><Button type="button" variant="outline">Cancel</Button></DialogClose>
              <Button type="submit">Save</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={!!confirm} onOpenChange={(o) => !o && setConfirm(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{confirm?.id ? "Delete this conversation?" : "Delete all conversations?"}</DialogTitle>
            <DialogDescription>This permanently removes {confirm?.id ? "it" : "every saved conversation"} from
              PreventVital. It cannot be undone.</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose asChild><Button variant="outline">Cancel</Button></DialogClose>
            <Button variant="destructive" onClick={() => {
              if (confirm?.id) onDelete(confirm.id)
              else onDeleteAll()
              setConfirm(null)
            }}>Delete</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
