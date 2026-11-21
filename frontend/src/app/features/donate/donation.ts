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

export { newIdempotencyKey } from '../../core/idempotency';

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
