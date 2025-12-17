/**
 * POST /api/devices/register - Device registration endpoint
 */

import { NextRequest, NextResponse } from 'next/server'
import { prisma } from '@/lib/db'
import { deviceRegistrationSchema } from '@/lib/validation'
import { parsePublicKey } from '@/lib/auth'

export async function POST(request: NextRequest) {
  try {
    // Parse request body
    const body = await request.json()

    // Validate schema
    const validationResult = deviceRegistrationSchema.safeParse(body)
    if (!validationResult.success) {
      return NextResponse.json(
        { error: 'Invalid request format', details: validationResult.error.errors },
        { status: 400 }
      )
    }

    const { device_id, name, public_key } = validationResult.data

    // Validate public key format
    try {
      parsePublicKey(public_key)
    } catch (error) {
      return NextResponse.json(
        { error: 'Invalid public key format' },
        { status: 400 }
      )
    }

    // Check if device already exists
    const existingDevice = await prisma.device.findUnique({
      where: { id: device_id },
    })

    if (existingDevice) {
      return NextResponse.json(
        { error: 'Device already registered' },
        { status: 409 }
      )
    }

    // Create device and device key
    const device = await prisma.device.create({
      data: {
        id: device_id,
        name: name || `Device ${device_id.slice(0, 8)}`,
        deviceKey: {
          create: {
            publicKey: public_key,
          },
        },
      },
      include: {
        deviceKey: true,
      },
    })

    return NextResponse.json({
      status: 'success',
      device: {
        id: device.id,
        name: device.name,
        registered_at: device.registeredAt,
      },
    })
  } catch (error) {
    console.error('Device registration error:', error)
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    )
  }
}
