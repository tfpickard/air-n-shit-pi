/**
 * API types for ingest requests and responses
 * Generated from ingest-request.schema.json and ingest-response.schema.json v1.0.0
 */

import { Reading } from './reading';
import { GPSFix } from './gps';

export interface IngestRequest {
  device_id: string;
  timestamp: string; // ISO 8601
  nonce: string; // UUID
  body_hash: string; // SHA-256 hex
  signature: string; // Ed25519 hex
  readings: Reading[];
  gps_fixes?: GPSFix[];
  schema_version: '1.0.0';
}

export type IngestStatus = 'success' | 'partial' | 'error';

export interface RejectedReading {
  id: string;
  reason: string;
  error_code?: string;
}

export interface IngestResponse {
  status: IngestStatus;
  timestamp: string;
  ingested_count: number;
  ingested_ids?: string[];
  rejected?: RejectedReading[];
  message?: string;
  schema_version: '1.0.0';
}

/**
 * Device registration request
 */
export interface DeviceRegistrationRequest {
  device_id: string;
  public_key: string; // Ed25519 public key (hex)
  name?: string;
  device_type?: string;
  location?: {
    name?: string;
    latitude?: number;
    longitude?: number;
  };
}

/**
 * Device registration response
 */
export interface DeviceRegistrationResponse {
  status: 'success' | 'error';
  device_id: string;
  message?: string;
  registered_at?: string;
}
