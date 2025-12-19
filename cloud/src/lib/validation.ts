/**
 * Zod schemas for request validation
 */

import { z } from 'zod'

// Sensor reading value schemas
export const scd40ValuesSchema = z.object({
  co2_ppm: z.number(),
  temperature_c: z.number().optional(),
  humidity_percent: z.number().optional(),
})

export const sgp40ValuesSchema = z.object({
  voc_index: z.number().min(0).max(500),
  iaq_index: z.number().min(0).max(500).optional(),
})

export const presenceValuesSchema = z.object({
  detected: z.boolean(),
  confidence: z.number().min(0).max(1).optional(),
})

// Reading schema
export const readingSchema = z.object({
  id: z.string().uuid(),
  device_id: z.string(),
  ts: z.string().datetime(),
  ts_epoch: z.number().int(),
  sensor_type: z.enum(['scd40', 'sgp40', 'presence']),
  values: z.union([scd40ValuesSchema, sgp40ValuesSchema, presenceValuesSchema]),
  schema_version: z.string().regex(/^\d+\.\d+\.\d+$/),
})

// Ingest request schema
export const ingestRequestSchema = z.object({
  device_id: z.string(),
  timestamp: z.string().datetime(),
  nonce: z.string().uuid(),
  body_hash: z.string(),
  signature: z.string(),
  body: z.object({
    readings: z.array(readingSchema),
  }),
})

// Device registration schema
export const deviceRegistrationSchema = z.object({
  device_id: z.string().uuid(),
  name: z.string().optional(),
  public_key: z.string(),
})

// Readings query schema
export const readingsQuerySchema = z.object({
  device_id: z.string().uuid(),
  from: z.string().datetime().optional(),
  to: z.string().datetime().optional(),
  sensor_type: z.enum(['scd40', 'sgp40', 'presence']).optional(),
  limit: z.number().int().min(1).max(10000).default(1000),
  offset: z.number().int().min(0).default(0),
})
