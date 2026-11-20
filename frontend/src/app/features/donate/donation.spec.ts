import { describe, expect, it, vi } from 'vitest';
import { Observable, Subject, of, throwError } from 'rxjs';
import { DonationStatusOut } from '../../api/models/donation-status-out';
import { formatFcfa, formatSignedFcfa, shortHash } from '../../shared/format';
import {
  isInternational, isMobileMethod, localPhone, maskName, newIdempotencyKey, parseAmount, pollStatus,
} from './donation';

const status = (value: DonationStatusOut['status']): DonationStatusOut => ({ id: 'd1', status: value, amount: 1000 });

describe('P2 — aides du parcours de don', () => {
  it('pré-remplit le numéro nigérien sans son préfixe et garde les autres entiers', () => {
    expect(localPhone('+22790123456')).toBe('90123456');
    expect(localPhone('+33612345678')).toBe('+33612345678');
    expect(localPhone(undefined)).toBe('');
    expect(isInternational('0033 6')).toBe(true);
    expect(isInternational('90 12')).toBe(false);
  });

  it('RG-DON-01 — montant libre en FCFA entiers, chiffres seulement', () => {
    expect(parseAmount('2 500')).toBe(2500);
    expect(parseAmount('1.5')).toBe(15);
    expect(parseAmount('abc')).toBeNull();
  });

  it('RG-DON-05 — aperçu du nom masqué, jamais le nom complet', () => {
    expect(maskName('aïcha  Moussa Garba')).toBe('A*** M***');
    expect(maskName('  ')).toBe('');
  });

  it('DON-03 — seuls les portefeuilles mobiles demandent un numéro', () => {
    expect(isMobileMethod('AIRTEL_MONEY')).toBe(true);
    expect(isMobileMethod('CARD')).toBe(false);
    expect(isMobileMethod(null)).toBe(false);
  });

  it('RG-DON-07 — une clé d’unicité au format UUID, différente à chaque tentative', () => {
    const first = newIdempotencyKey();
    expect(first).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(newIdempotencyKey()).not.toBe(first);
    // Navigateur ancien sans randomUUID : repli sur getRandomValues.
    Object.defineProperty(crypto, 'randomUUID', { value: undefined, configurable: true });
    try {
      expect(newIdempotencyKey()).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab]/);
    } finally {
      delete (crypto as { randomUUID?: unknown }).randomUUID;
    }
    expect(typeof crypto.randomUUID).toBe('function');
  });

  it('interroge jusqu’au statut définitif, en ignorant une coupure passagère', () => {
    vi.useFakeTimers();
    const answers: Observable<DonationStatusOut>[] = [
      of(status('PENDING')),
      throwError(() => new Error('réseau')),
      of(status('SUCCEEDED')),
      of(status('SUCCEEDED')),
    ];
    const seen: string[] = [];
    let done = false;
    pollStatus(() => answers.shift()!, 3000, 60_000).subscribe({
      next: (value) => seen.push(value.status),
      complete: () => (done = true),
    });
    vi.advanceTimersByTime(6000);
    expect(seen).toEqual(['PENDING', 'SUCCEEDED']);
    expect(done).toBe(true);
    vi.useRealTimers();
  });

  it('s’arrête au bout du délai même sans réponse définitive, sans doubler une requête lente', () => {
    vi.useFakeTimers();
    let calls = 0;
    const slow = new Subject<DonationStatusOut>();
    let done = false;
    pollStatus(() => (++calls === 1 ? slow : of(status('PENDING'))), 3000, 9000).subscribe({ complete: () => (done = true) });
    vi.advanceTimersByTime(6000);
    expect(calls).toBe(1);
    slow.next(status('PENDING'));
    slow.complete();
    vi.advanceTimersByTime(3000);
    expect(calls).toBe(2);
    expect(done).toBe(true);
    vi.useRealTimers();
  });
});

describe('B15 — registre lisible', () => {
  it('signe les montants et abrège les empreintes', () => {
    expect(formatSignedFcfa(1000)).toBe(`+ ${formatFcfa(1000)}`);
    expect(formatSignedFcfa(-500)).toBe(`− ${formatFcfa(500)}`);
    expect(shortHash('a'.repeat(64))).toBe(`${'a'.repeat(8)}…${'a'.repeat(6)}`);
    expect(shortHash('abc')).toBe('abc');
  });
});
