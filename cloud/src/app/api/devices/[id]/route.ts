/**
 * GET /api/devices/:id - Get device detail
 */

import { NextRequest, NextResponse } from 'next/server'
import { prisma } from '@/lib/db'

export async function GET(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const { id } = params

    const device = await prisma.device.findUnique({
      where: { id },
      include: {
        readings: {
          take: 100,
          orderBy: { edgeTs: 'desc' },
        },
        gpsFixes: {
          take: 1,
          orderBy: { edgeTs: 'desc' },
        },
        alerts: {
          where: { status: 'active' },
        },
      },
    })

    if (!device) {
      return NextResponse.json(
        { error: 'Device not found' },
        { status: 404 }
      )
    }

    return NextResponse.json({ device })
  } catch (error) {
    console.error('Device detail error:', error)
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    )
  }
}
