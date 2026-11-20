import { Pipe, PipeTransform } from '@angular/core';

/** B15 — « 10 000 FCFA » : espace comme séparateur de milliers, aucune décimale. */
export function formatFcfa(amount: number): string {
  const digits = Math.round(amount).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  return `${digits} FCFA`;
}

/** Nombre entier avec séparateur de milliers (B15). */
export function formatCount(value: number): string {
  return Math.round(value).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
}

/** « 800 m » ou « 1,2 km ». */
export function formatDistance(meters: number): string {
  if (meters < 1000) return `${Math.round(meters / 10) * 10} m`;
  return `${(meters / 1000).toFixed(1).replace('.', ',')} km`;
}

/** B15 — dates « jj/mm/aaaa » en heure de Niamey. */
export function formatDate(value: string | Date): string {
  const date = typeof value === 'string' ? new Date(value) : value;
  return new Intl.DateTimeFormat('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    timeZone: 'Africa/Niamey',
  }).format(date);
}

/** Montant signé du registre : « + 1 000 FCFA » ou « − 500 FCFA » (vrai signe moins). */
export function formatSignedFcfa(amount: number): string {
  return `${amount < 0 ? '−' : '+'} ${formatFcfa(Math.abs(amount))}`;
}

/** Empreinte abrégée pour l'écran : début et fin ; la valeur entière reste copiable. */
export function shortHash(hash: string): string {
  return hash.length > 14 ? `${hash.slice(0, 8)}…${hash.slice(-6)}` : hash;
}

/** B15 — date et heure « jj/mm/aaaa hh:mm » en heure de Niamey. */
export function formatDateTime(value: string | Date): string {
  const date = typeof value === 'string' ? new Date(value) : value;
  return new Intl.DateTimeFormat('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Africa/Niamey',
  }).format(date);
}

@Pipe({ name: 'fcfa' })
export class FcfaPipe implements PipeTransform {
  transform(value: number | null | undefined): string {
    return formatFcfa(value ?? 0);
  }
}

@Pipe({ name: 'count' })
export class CountPipe implements PipeTransform {
  transform(value: number | null | undefined): string {
    return formatCount(value ?? 0);
  }
}

@Pipe({ name: 'niameyDate' })
export class NiameyDatePipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    return value ? formatDate(value) : '';
  }
}

@Pipe({ name: 'signedFcfa' })
export class SignedFcfaPipe implements PipeTransform {
  transform(value: number | null | undefined): string {
    return formatSignedFcfa(value ?? 0);
  }
}

@Pipe({ name: 'niameyDateTime' })
export class NiameyDateTimePipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    return value ? formatDateTime(value) : '';
  }
}

@Pipe({ name: 'shortHash' })
export class ShortHashPipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    return shortHash(value ?? '');
  }
}
