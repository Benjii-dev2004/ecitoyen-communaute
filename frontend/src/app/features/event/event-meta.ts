import { EventOut } from '../../api/models/event-out';

export type EventType = EventOut['type'];
export type EventStatus = EventOut['status'];

/** A8.6 — types de séance, chacun avec son icône et sa teinte (charte A11.1). */
export const EVENT_TYPES: readonly { id: EventType; icon: string; tone: string }[] = [
  { id: 'SALUBRITE', icon: 'trash-outline', tone: 'green' },
  { id: 'PLANTATION', icon: 'leaf-outline', tone: 'green' },
  { id: 'REPARATION', icon: 'hammer-outline', tone: 'amber' },
  { id: 'SENSIBILISATION', icon: 'megaphone-outline', tone: 'orange' },
  { id: 'AUTRE', icon: 'people-outline', tone: 'blue' },
];

/** RG-SEA-01 — durées proposées, de 30 minutes à 8 heures. */
export const DURATIONS = [30, 60, 90, 120, 180, 240, 360, 480] as const;

export function eventIcon(type: EventType): string {
  return EVENT_TYPES.find((item) => item.id === type)?.icon ?? 'people-outline';
}

/** Le QR est une adresse : l'appareil photo du téléphone ouvre directement le pointage. */
export function checkinUrl(origin: string, eventId: string, code: string): string {
  return `${origin}/pointer?e=${encodeURIComponent(eventId)}&c=${encodeURIComponent(code)}`;
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Lit un QR de présence ; tout autre contenu est ignoré. */
export function parseCheckin(text: string): { eventId: string; code: string } | null {
  try {
    const url = new URL(text);
    const eventId = url.searchParams.get('e') ?? '';
    const code = url.searchParams.get('c') ?? '';
    if (url.pathname !== '/pointer' || !UUID.test(eventId) || !/^\d{6}$/.test(code)) return null;
    return { eventId, code };
  } catch {
    return null;
  }
}

/** Date et heure saisies, à l'heure de Niamey (UTC+1 toute l'année). */
export function niameyIso(date: string, time: string): string {
  return `${date}T${time}:00+01:00`;
}

/** Date (aaaa-mm-jj) et heure (hh:mm) à l'heure de Niamey, pour pré-remplir le formulaire. */
export function niameyParts(iso: string): { date: string; time: string } {
  const shifted = new Date(new Date(iso).getTime() + 3_600_000).toISOString();
  return { date: shifted.slice(0, 10), time: shifted.slice(11, 16) };
}

export function addMinutes(iso: string, minutes: number): string {
  return new Date(new Date(iso).getTime() + minutes * 60_000).toISOString();
}
