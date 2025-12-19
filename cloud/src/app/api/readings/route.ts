/**
 * GET /api/readings - Query historical readings
 */

import { NextRequest, NextResponse } from 'next/server'
import { prisma } from '@/lib/db'

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams
    const deviceId = searchParams.get('device_id')
    const fromTs = searchParams.get('from')
    const toTs = searchParams.get('to')
    const sensorType = searchParams.get('sensor_type')
    const limit = parseInt(searchParams.get('limit') || '1000')
    const offset = parseInt(searchParams.get('offset') || '0')

    if (!deviceId) {
      return NextResponse.json(
        { error: 'device_id is required' },
        { status: 400 }
      )
    }

    // Build query
    const where: any = { deviceId }

    if (sensorType) {
      where.sensorType = sensorType
    }

    if (fromTs) {
      where.edgeTs = { ...where.edgeTs, gte: new Date(fromTs) }
    }

    if (toTs) {
      where.edgeTs = { ...where.edgeTs, lte: new Date(toTs) }
    }

    const readings = await prisma.reading.findMany({
      where,
      orderBy: { edgeTs: 'desc' },
      take: Math.min(limit, 10000),
      skip: offset,
    })

    return NextResponse.json({ readings })
  } catch (error) {
    console.error('Readings query error:', error)
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    )
  }
}
