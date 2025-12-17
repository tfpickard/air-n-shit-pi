import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'Air Quality Monitor',
  description: 'Real-time IoT sensor monitoring dashboard',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
