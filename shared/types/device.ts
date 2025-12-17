/**
 * Device types
 * Generated from device.schema.json v1.0.0
 */

export type DeviceHealthStatus = 'healthy' | 'degraded' | 'critical' | 'offline';

export interface DeviceLocation {
  name?: string;
  latitude?: number;
  longitude?: number;
}

export interface Device {
  id: string;
  name?: string;
  device_type?: string;
  software_version?: string;
  registered_at?: string;
  last_seen_at?: string;
  health_status?: DeviceHealthStatus;
  location?: DeviceLocation;
  metadata?: Record<string, unknown>;
  schema_version: '1.0.0';
}

/**
 * Check if device is online (seen in last 10 minutes)
 */
export function isDeviceOnline(device: Device): boolean {
  if (!device.last_seen_at) {
    return false;
  }
  const lastSeen = new Date(device.last_seen_at);
  const now = new Date();
  const diffMs = now.getTime() - lastSeen.getTime();
  const diffMinutes = diffMs / (1000 * 60);
  return diffMinutes < 10;
}

/**
 * Get device status color for UI
 */
export function getDeviceStatusColor(device: Device): string {
  if (!isDeviceOnline(device)) {
    return 'gray';
  }
  switch (device.health_status) {
    case 'healthy':
      return 'green';
    case 'degraded':
      return 'yellow';
    case 'critical':
      return 'red';
    case 'offline':
      return 'gray';
    default:
      return 'gray';
  }
}
