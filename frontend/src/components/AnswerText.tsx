// A quoted answer: sentences run on as a paragraph, and a list of the source stays a list (audit package 5, AUD-05-002).
import * as React from "react"

const BULLET = "\n• "

export type Quoted = { text: string; citations: number[] }

export function splitQuote(text: string): { lead: string; items: string[] } {
  const [lead, ...items] = text.split(BULLET)
  return { lead, items }
}

export function AnswerText({ sentences, cite, className }: {
  sentences: Quoted[]; cite: (n: number) => React.ReactNode; className?: string
}) {
  const blocks: React.ReactNode[] = []
  let run: React.ReactNode[] = []
  const flush = () => { if (run.length) blocks.push(<p key={blocks.length}>{run}</p>); run = [] }
  sentences.forEach((s, i) => {
    const { lead, items } = splitQuote(s.text)
    run.push(<React.Fragment key={i}>{lead}{s.citations.map((n) => <React.Fragment key={n}>{cite(n)}</React.Fragment>)}{" "}</React.Fragment>)
    if (items.length) {
      flush()
      blocks.push(<ul key={blocks.length} className="list-disc pl-6">{items.map((x, j) => <li key={j}>{x}</li>)}</ul>)
    }
  })
  flush()
  return <div className={className}>{blocks}</div>
}
