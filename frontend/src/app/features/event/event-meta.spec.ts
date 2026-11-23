import jsQR from 'jsqr';
import qrcode from 'qrcode-generator';
import { describe, expect, it } from 'vitest';
import { addMinutes, checkinUrl, eventIcon, niameyIso, niameyParts, parseCheckin } from './event-meta';
import { qrPath } from './qr-path';

const ID = '11111111-1111-4111-8111-111111111111';

describe('A8.6 — séances', () => {
  it('SEA-04 — le QR est une adresse qui porte la séance et le code', () => {
    const url = checkinUrl('https://app.test', ID, '123456');
    expect(url).toBe(`https://app.test/pointer?e=${ID}&c=123456`);
    expect(parseCheckin(url)).toEqual({ eventId: ID, code: '123456' });
  });

  it('ignore tout autre contenu scanné', () => {
    expect(parseCheckin('bonjour')).toBeNull();
    expect(parseCheckin('https://autre.test/ailleurs?e=x&c=123456')).toBeNull();
    expect(parseCheckin(`https://app.test/pointer?e=${ID}&c=12`)).toBeNull();
    expect(parseCheckin('https://app.test/pointer?e=pas-un-id&c=123456')).toBeNull();
  });

  it('B15 — les heures saisies sont celles de Niamey (UTC+1)', () => {
    const iso = niameyIso('2026-12-05', '08:30');
    expect(new Date(iso).toISOString()).toBe('2026-12-05T07:30:00.000Z');
    expect(niameyParts('2026-12-05T07:30:00Z')).toEqual({ date: '2026-12-05', time: '08:30' });
    expect(niameyParts('2026-12-05T23:30:00Z')).toEqual({ date: '2026-12-06', time: '00:30' });
    expect(addMinutes(iso, 90)).toBe('2026-12-05T09:00:00.000Z');
  });

  it('SEA-04 — le QR affiché par l’animateur est bien relu par le scanner', () => {
    const url = checkinUrl('https://app.test', ID, '654321');
    const code = qrcode(0, 'M');
    code.addData(url);
    code.make();
    const modules = code.getModuleCount();
    const scale = 6;
    const side = (modules + 6) * scale;
    const pixels = new Uint8ClampedArray(side * side * 4).fill(255);
    for (let y = 0; y < side; y++) {
      for (let x = 0; x < side; x++) {
        const row = Math.floor(y / scale) - 3;
        const column = Math.floor(x / scale) - 3;
        if (row >= 0 && column >= 0 && row < modules && column < modules && code.isDark(row, column)) {
          pixels.fill(0, (y * side + x) * 4, (y * side + x) * 4 + 3);
        }
      }
    }
    expect(parseCheckin(jsQR(pixels, side, side)?.data ?? '')).toEqual({ eventId: ID, code: '654321' });
  });

  it('dessine un QR et associe une icône à chaque type', () => {
    const qr = qrPath(checkinUrl('https://app.test', ID, '123456'));
    expect(qr.size).toBeGreaterThan(20);
    expect(qr.path.startsWith('M')).toBe(true);
    expect(eventIcon('PLANTATION')).toBe('leaf-outline');
  });
});
