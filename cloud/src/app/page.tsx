/**
 * Home page - Devices overview
 */

import Link from 'next/link'
import { prisma } from '@/lib/db'

export default async function Home() {
  const devices = await prisma.device.findMany({
    orderBy: { registeredAt: 'desc' },
  })

  return (
    <main className="min-h-screen p-8">
      <div className="max-w-6xl mx-auto">
        <h1 className="text-4xl font-bold mb-8">Air Quality Monitoring</h1>

        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {devices.map((device) => (
            <Link
              key={device.id}
              href={`/devices/${device.id}`}
              className="block p-6 bg-white rounded-lg shadow hover:shadow-lg transition-shadow"
            >
              <h2 className="text-xl font-semibold mb-2">{device.name || device.id}</h2>
              <p className="text-sm text-gray-600">
                Type: {device.deviceType}
              </p>
              <p className="text-sm text-gray-600">
                Last seen: {device.lastSeenAt ? new Date(device.lastSeenAt).toLocaleString() : 'Never'}
              </p>
              <p className="text-sm">
                Status: <span className={device.healthStatus === 'healthy' ? 'text-green-600' : 'text-yellow-600'}>
                  {device.healthStatus || 'Unknown'}
                </span>
              </p>
            </Link>
          ))}
        </div>

        {devices.length === 0 && (
          <div className="text-center py-12">
            <p className="text-gray-600">No devices registered yet.</p>
            <p className="text-sm text-gray-500 mt-2">
              Register a device using the provisioning script on your edge device.
            </p>
          </div>
        )}
      </div>
    </main>
  )
}
