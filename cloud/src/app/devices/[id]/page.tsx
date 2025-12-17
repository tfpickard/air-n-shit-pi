/**
 * Device detail page
 */

import { prisma } from '@/lib/db'
import { notFound } from 'next/navigation'

export default async function DevicePage({ params }: { params: { id: string } }) {
  const device = await prisma.device.findUnique({
    where: { id: params.id },
    include: {
      readings: {
        take: 100,
        orderBy: { edgeTs: 'desc' },
      },
      alerts: {
        where: { status: 'active' },
      },
    },
  })

  if (!device) {
    notFound()
  }

  // Group readings by sensor type
  const readingsBySensor = device.readings.reduce((acc, reading) => {
    if (!acc[reading.sensorType]) {
      acc[reading.sensorType] = []
    }
    acc[reading.sensorType].push(reading)
    return acc
  }, {} as Record<string, typeof device.readings>)

  return (
    <main className="min-h-screen p-8">
      <div className="max-w-6xl mx-auto">
        <h1 className="text-4xl font-bold mb-2">{device.name || device.id}</h1>
        <p className="text-gray-600 mb-8">Device ID: {device.id}</p>

        {/* Device Info */}
        <div className="bg-white rounded-lg shadow p-6 mb-6">
          <h2 className="text-2xl font-semibold mb-4">Device Information</h2>
          <dl className="grid grid-cols-2 gap-4">
            <div>
              <dt className="text-sm text-gray-600">Status</dt>
              <dd className="font-semibold">{device.healthStatus || 'Unknown'}</dd>
            </div>
            <div>
              <dt className="text-sm text-gray-600">Last Seen</dt>
              <dd className="font-semibold">
                {device.lastSeenAt ? new Date(device.lastSeenAt).toLocaleString() : 'Never'}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-gray-600">Registered</dt>
              <dd className="font-semibold">{new Date(device.registeredAt).toLocaleString()}</dd>
            </div>
            <div>
              <dt className="text-sm text-gray-600">Type</dt>
              <dd className="font-semibold">{device.deviceType}</dd>
            </div>
          </dl>
        </div>

        {/* Active Alerts */}
        {device.alerts.length > 0 && (
          <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-6 mb-6">
            <h2 className="text-2xl font-semibold mb-4 text-yellow-800">Active Alerts</h2>
            <ul className="space-y-2">
              {device.alerts.map((alert) => (
                <li key={alert.id} className="text-yellow-800">
                  {alert.alertType}: {alert.actualValue} (threshold: {alert.thresholdValue})
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Latest Readings */}
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-2xl font-semibold mb-4">Latest Readings</h2>

          {Object.entries(readingsBySensor).map(([sensorType, readings]) => (
            <div key={sensorType} className="mb-6 last:mb-0">
              <h3 className="text-lg font-semibold mb-2 capitalize">{sensorType}</h3>
              {readings[0] && (
                <div className="bg-gray-50 p-4 rounded">
                  <p className="text-sm text-gray-600 mb-2">
                    {new Date(readings[0].edgeTs).toLocaleString()}
                  </p>
                  <pre className="text-sm">{JSON.stringify(readings[0].values, null, 2)}</pre>
                </div>
              )}
            </div>
          ))}

          {device.readings.length === 0 && (
            <p className="text-gray-600">No readings yet.</p>
          )}
        </div>
      </div>
    </main>
  )
}
