import type { HTMLAttributes } from 'react'
import Confirm from './Confirm'

type Props = {
  question: string
  pending: boolean
  onCancel: () => void
  onConfirm: () => void
  hint?: HTMLAttributes<HTMLButtonElement>
}

export default function ConfirmAbandon(props: Props) {
  return <Confirm {...props} tone="danger" confirmLabel="Sí, abandonar" pendingLabel="Abandonando…" />
}
