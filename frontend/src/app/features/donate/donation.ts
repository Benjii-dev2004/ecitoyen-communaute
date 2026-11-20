import { Observable, catchError, EMPTY, exhaustMap, take, takeWhile, timer } from 'rxjs';
import { DonationIn } from '../../api/models/donation-in';
import { DonationStatusOut } from '../../api/models/donation-status-out';

export type PaymentMethod = DonationIn['method'];
export type DonationStatus = DonationStatusOut['status'];

/** DON-03 — moyens de paiement, sans logo de marque ; la carte passe par une page de paiement. */
export const METHODS: readonly { id: PaymentMethod; icon: string; tone: string; mobile: boolean }[] = [
  { id: 'AIRTEL_MONEY', icon: 'phone-portrait-outline', tone: 'orange', mobile: true },
  { id: 'MOOV_MONEY', icon: 'phone-portrait-outline', tone: 'blue', mobile: true },
  { id: 'ZAMANI_CASH', icon: 'phone-portrait-outline', tone: 'amber', mobile: true },
  { id: 'CARD', icon: 'card-outline', tone: 'ink', mobile: false },
];

/** P2 — l'écran d'attente interroge le statut toutes les 3 s, pendant 3 min au plus. */
export const POLL_MS = 3000;
export const POLL_LIMIT_MS = 180_000;

export function isMobileMethod(method: PaymentMethod | null): boolean {
  return METHODS.some((item) => item.id === method && item.mobile);
}

/** « +22790123456 » devient « 90123456 » (préfixe affiché à part) ; les autres pays restent entiers. */
export function localPhone(phone: string | null | undefined): string {
  const value = phone ?? '';
  return /^\+227\d{8}$/.test(value) ? value.slice(4) : value;
}

/** Numéro international saisi (« + » ou « 00 ») : le préfixe +227 n'est plus affiché. */
export function isInternational(phone: string): boolean {
  return /^\s*(\+|00)/.test(phone);
}

/** RG-DON-05 — aperçu du nom public, comme le serveur : « Aïcha Moussa » devient « A*** M*** ». */
export function maskName(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => `${part[0].toUpperCase()}***`)
    .join(' ');
}

/** Montant saisi librement : chiffres seulement, FCFA entiers (RG-DON-01). */
export function parseAmount(text: string): number | null {
  const digits = text.replace(/\D/g, '').slice(0, 9);
  return digits ? Number(digits) : null;
}

/**
 * RG-DON-07 — clé d'unicité d'une tentative de paiement. Elle reste la même tant que le donateur
 * ne change rien : un double toucher ou un renvoi après coupure réseau ne crée pas deux dons.
 */
export function newIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') return crypto.randomUUID();
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

/**
 * Interroge le statut jusqu'à une réponse définitive ou la fin du délai. Une requête lente n'est
 * jamais doublée et une erreur réseau passagère n'arrête pas l'attente.
 */
export function pollStatus(
  fetch: () => Observable<DonationStatusOut>,
  every = POLL_MS,
  limit = POLL_LIMIT_MS,
): Observable<DonationStatusOut> {
  return timer(0, every).pipe(
    take(Math.floor(limit / every) + 1),
    exhaustMap(() => fetch().pipe(catchError(() => EMPTY))),
    takeWhile((status) => status.status === 'PENDING', true),
  );
}
