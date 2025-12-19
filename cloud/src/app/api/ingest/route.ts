/**
 * POST /api/ingest - Device data ingestion endpoint
 *
 * Receives signed sensor readings from edge devices
 */

import { NextRequest, NextResponse } from 'next/server'
import { prisma } from '@/lib/db'
import { verifySignature } from '@/lib/auth'
import { ingestRequestSchema } from '@/lib/validation'

export async function POST(request: NextRequest) {
  try {
    // Parse request body
    const body = await request.json()

    // Validate schema
    const validationResult = ingestRequestSchema.safeParse(body)
    if (!validationResult.success) {
      return NextResponse.json(
        { error: 'Invalid request format', details: validationResult.error.errors },
        { status: 400 }
      )
    }

    const signedRequest = validationResult.data

    // Get device public key
    const deviceKey = await prisma.deviceKey.findUnique({
      where: { deviceId: signedRequest.device_id },
    })

    if (!deviceKey) {
      return NextResponse.json(
        { error: 'Device not registered' },
        { status: 401 }
      )
    }

    // Verify signature
    try {
      await verifySignature(signedRequest, deviceKey.publicKey)
    } catch (error) {
      console.error('Signature verification failed:', error)
      return NextResponse.json(
        { error: 'Signature verification failed' },
        { status: 401 }
      )
    }

    // Check nonce for replay protection
    const existingNonce = await prisma.requestNonce.findUnique({
      where: { nonce: signedRequest.nonce },
    })

    if (existingNonce) {
      return NextResponse.json(
        { error: 'Duplicate nonce (replay attack?)' },
        { status: 400 }
      )
    }

    // Store nonce
    await prisma.requestNonce.create({
      data: {
        nonce: signedRequest.nonce,
        deviceId: signedRequest.device_id,
      },
    })

    // Insert readings
    const readings = signedRequest.body.readings
    const ingestedIds: string[] = []

    for (const reading of readings) {
      try {
        await prisma.reading.create({
          data: {
            id: reading.id,
            deviceId: reading.device_id,
            edgeTs: new Date(reading.ts),
            sensorType: reading.sensor_type,
            values: reading.values,
            schemaVersion: reading.schema_version,
          },
        })
        ingestedIds.push(reading.id)
      } catch (error) {
        // Skip duplicates (idempotency)
        if ((error as any).code === 'P2002') {
          ingestedIds.push(reading.id)
          continue
        }
        console.error('Failed to insert reading:', reading.id, error)
      }
    }

    // Update device last_seen_at
    await prisma.device.update({
      where: { id: signedRequest.device_id },
      data: { lastSeenAt: new Date() },
    })

    // Clean up old nonces (older than 10 minutes)
    const tenMinutesAgo = new Date(Date.now() - 10 * 60 * 1000)
    await prisma.requestNonce.deleteMany({
      where: { timestamp: { lt: tenMinutesAgo } },
    })

    return NextResponse.json({
      status: 'success',
      ingested_count: ingestedIds.length,
      ingested_ids: ingestedIds,
      rejected: [],
    })
  } catch (error) {
    console.error('Ingest error:', error)
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    )
  }
}
