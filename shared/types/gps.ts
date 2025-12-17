/**
 * GPS fix types
 * Generated from gps.schema.json v1.0.0
 */

export interface GPSFix {
  id: string;
  device_id: string;
  ts: string; // ISO 8601
  ts_epoch: number;
  latitude?: number;
  longitude?: number;
  altitude?: number;
  speed?: number;
  course?: number;
  fix_quality?: number;
  satellites?: number;
  hdop?: number;
  schema_version: '1.0.0';
}

/**
 * Check if GPS fix has valid coordinates
 */
export function hasValidCoordinates(fix: GPSFix): boolean {
  return (
    fix.latitude !== undefined &&
    fix.longitude !== undefined &&
    fix.fix_quality !== undefined &&
    fix.fix_quality >= 1
  );
}

/**
 * Format coordinates as human-readable string
 */
export function formatCoordinates(fix: GPSFix): string | null {
  if (!hasValidCoordinates(fix)) {
    return null;
  }
  const lat = fix.latitude!.toFixed(6);
  const lon = fix.longitude!.toFixed(6);
  const latDir = fix.latitude! >= 0 ? 'N' : 'S';
  const lonDir = fix.longitude! >= 0 ? 'E' : 'W';
  return `${Math.abs(parseFloat(lat))}°${latDir}, ${Math.abs(parseFloat(lon))}°${lonDir}`;
}
