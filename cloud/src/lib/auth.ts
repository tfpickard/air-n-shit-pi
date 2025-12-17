/**
 * Ed25519 signature verification for device authentication
 */

import * as crypto from 'crypto'

export interface SignedRequest {
  device_id: string
  timestamp: string
  nonce: string
  body_hash: string
  signature: string
  body: any
}

export async function verifySignature(
  signedRequest: SignedRequest,
  publicKey: string,
  timestampWindowSeconds: number = 300
): Promise<boolean> {
  const { device_id, timestamp, nonce, body_hash, signature, body } = signedRequest

  // Validate required fields
  if (!device_id || !timestamp || !nonce || !body_hash || !signature || !body) {
    throw new Error('Missing required fields in signed request')
  }

  // Verify timestamp is within window
  const requestTime = new Date(timestamp)
  const now = new Date()
  const ageSeconds = Math.abs((now.getTime() - requestTime.getTime()) / 1000)

  if (ageSeconds > timestampWindowSeconds) {
    throw new Error(`Timestamp out of window: ${ageSeconds}s > ${timestampWindowSeconds}s`)
  }

  // Verify body hash
  const bodyJson = JSON.stringify(body, Object.keys(body).sort())
  const computedHash = crypto.createHash('sha256').update(bodyJson).digest('hex')

  if (computedHash !== body_hash) {
    throw new Error('Body hash mismatch')
  }

  // Reconstruct message and verify signature
  const message = `${device_id}||${timestamp}||${nonce}||${body_hash}`
  const messageBuffer = Buffer.from(message, 'utf-8')
  const signatureBuffer = Buffer.from(signature, 'hex')

  // Parse PEM public key
  const publicKeyBuffer = Buffer.from(publicKey, 'utf-8')
  const publicKeyObject = crypto.createPublicKey({
    key: publicKeyBuffer,
    format: 'pem',
  })

  // Verify signature
  const isValid = crypto.verify(null, messageBuffer, publicKeyObject, signatureBuffer)

  if (!isValid) {
    throw new Error('Invalid signature')
  }

  return true
}

export function parsePublicKey(publicKeyPem: string): string {
  // Ensure proper PEM format
  if (!publicKeyPem.includes('BEGIN PUBLIC KEY')) {
    throw new Error('Invalid public key format')
  }
  return publicKeyPem
}
