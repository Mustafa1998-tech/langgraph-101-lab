/** Small helpers shared by the screens. */

import { Button, InlineNotification, Tag } from '@carbon/react'

export function PageHeading({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <header className="page-heading">
      <h1 className="page-heading__title">{title}</h1>
      <p className="page-heading__subtitle">{subtitle}</p>
    </header>
  )
}

export function StatusTag({
  ok,
  labelOk,
  labelFail,
}: {
  ok: boolean
  labelOk: string
  labelFail: string
}) {
  return <Tag type={ok ? 'green' : 'red'}>{ok ? labelOk : labelFail}</Tag>
}

export function JsonViewer({ value, label }: { value: unknown; label?: string }) {
  return (
    <div className="json-viewer">
      {label ? <div className="json-viewer__label">{label}</div> : null}
      <pre dir="ltr">{JSON.stringify(value, null, 2)}</pre>
    </div>
  )
}

export function NodeTrace({ nodes }: { nodes: string[] }) {
  if (nodes.length === 0) return null
  return (
    <ol className="node-trace" aria-label="executed nodes">
      {nodes.map((node, index) => (
        <li key={`${node}-${index}`}>
          <Tag type="cool-gray">
            {index + 1}. {node}
          </Tag>
        </li>
      ))}
    </ol>
  )
}

export function ErrorNotification({
  title,
  detail,
  onRetry,
  retryLabel,
}: {
  title: string
  detail?: string | null
  onRetry?: () => void
  retryLabel?: string
}) {
  return (
    <div className="error-block">
      <InlineNotification
        kind="error"
        lowContrast
        title={title}
        subtitle={detail ?? undefined}
        onClose={() => undefined}
      />
      {onRetry ? (
        <Button kind="ghost" size="sm" onClick={onRetry}>
          {retryLabel ?? 'Retry'}
        </Button>
      ) : null}
    </div>
  )
}
