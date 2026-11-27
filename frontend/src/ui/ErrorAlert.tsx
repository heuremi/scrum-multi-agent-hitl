import type { ReactNode } from 'react'
import Icon from './Icon'

export default function ErrorAlert({ children }: { children: ReactNode }) {
  return (
    <div className="alert" role="alert">
      <Icon name="alert" />
      <p className="alert__text">{children}</p>
    </div>
  )
}
