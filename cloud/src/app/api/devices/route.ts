/**
 * GET /api/devices - List all devices
 */

import { NextResponse } from 'next/server'
import { prisma } from '@/lib/db'

export async function GET() {
  try {
    const devices = await prisma.device.findMany({
      select: {
        id: true,
        name: true,
        deviceType: true,
        registeredAt: true,
        lastSeenAt: true,
        healthStatus: true,
      },
      orderBy: { registeredAt: 'desc' },
    })

    return NextResponse.json({ devices })
  } catch (error) {
    console.error('Devices list error:', error)
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    )
  }
}
