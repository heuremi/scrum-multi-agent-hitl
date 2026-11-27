import { errorMessage } from '../api/client'
import ConfirmAbandon from './ConfirmAbandon'
import ErrorAlert from './ErrorAlert'
import { hintProps, type Hint } from './hint'
import { useConfirm } from './useConfirm'

export type RetryAction = 'retry' | 'abandon'

type Props = {
  retrying: boolean
  abandoning: boolean
  error: unknown
  abandonQuestion: string
  onRetry: () => void
  onAbandon: () => void
  onHint?: Hint<RetryAction>
}

/** What a stopped step offers: repeat it, or abandon after confirming. */
export default function RetryActions({ retrying, abandoning, error, abandonQuestion, onRetry, onAbandon, onHint }: Props) {
  const confirm = useConfirm<'abandon'>()
  const busy = retrying || abandoning

  return (
    <div className="actions-box">
      {error != null && <ErrorAlert>{errorMessage(error)}</ErrorAlert>}
      {confirm.confirming ? (
        <ConfirmAbandon
          question={abandonQuestion}
          pending={abandoning}
          onCancel={() => {
            confirm.cancel()
            onHint?.(null)
          }}
          onConfirm={onAbandon}
          hint={hintProps(onHint, 'abandon')}
        />
      ) : (
        <div className="foot">
          <button
            ref={confirm.trigger('abandon')}
            type="button"
            className="button button--quiet-danger"
            disabled={busy}
            onClick={() => confirm.ask('abandon')}
            {...hintProps(onHint, 'abandon')}
          >
            Abandonar
          </button>
          <button
            type="button"
            className="button foot__primary"
            disabled={busy}
            onClick={onRetry}
            {...hintProps(onHint, 'retry')}
          >
            {retrying ? 'Reintentando…' : 'Reintentar'}
          </button>
        </div>
      )}
    </div>
  )
}
