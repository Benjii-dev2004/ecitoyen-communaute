import { describe, expect, it } from 'vitest';
import { compressPhoto, exifSegment, insertSegment, uprightExif } from './photo-compress';

/** Bloc EXIF minimal : une seule entrée, l'orientation, ici 6 (photo tournée). */
function exif(little: boolean): number[] {
  const u16 = (value: number) => (little ? [value & 255, value >> 8] : [value >> 8, value & 255]);
  const u32 = (value: number) => (little ? [value, 0, 0, 0] : [0, 0, 0, value]);
  const tiff = [
    ...(little ? [0x49, 0x49] : [0x4d, 0x4d]), ...u16(42), ...u32(8),
    ...u16(1), ...u16(0x0112), ...u16(3), ...u32(1), ...u16(6), 0, 0, ...u32(0),
  ];
  const body = [0x45, 0x78, 0x69, 0x66, 0, 0, ...tiff];
  const size = body.length + 2;
  return [0xff, 0xe1, size >> 8, size & 255, ...body];
}

const JFIF = [0xff, 0xe0, 0, 4, 0x4a, 0x46];
const SCAN = [0xff, 0xda, 0, 2, 1, 2, 3, 0xff, 0xd9];

describe('B14 — photo allégée qui garde sa date et sa position', () => {
  it('retrouve le bloc EXIF d’un JPEG', () => {
    const segment = exif(true);
    const jpeg = new Uint8Array([0xff, 0xd8, ...JFIF, ...segment, ...SCAN]);
    expect([...exifSegment(jpeg)!]).toEqual(segment);
    expect(exifSegment(new Uint8Array([0xff, 0xd8, ...JFIF, ...SCAN]))).toBeNull();
    expect(exifSegment(new Uint8Array([1, 2, 3, 4]))).toBeNull();
  });

  it.each([true, false])('remet l’orientation à « normale » (petit-boutiste : %s)', (little) => {
    const segment = new Uint8Array(exif(little));
    const upright = uprightExif(segment);
    const value = 10 + 8 + 2 + 8;
    expect(new DataView(upright.buffer).getUint16(value, little)).toBe(1);
    expect(new DataView(segment.buffer).getUint16(value, little)).toBe(6);
  });

  it('laisse intact un bloc illisible', () => {
    const broken = new Uint8Array([0xff, 0xe1, 0, 8, 0x45, 0x78, 0x69, 0x66, 0, 0]);
    expect([...uprightExif(broken)]).toEqual([...broken]);
  });

  it('replace le bloc après l’en-tête JFIF', () => {
    const jpeg = new Uint8Array([0xff, 0xd8, ...JFIF, ...SCAN]);
    const segment = new Uint8Array(exif(true));
    const merged = insertSegment(jpeg, segment);
    expect([...merged.slice(2, 8)]).toEqual(JFIF);
    expect([...exifSegment(merged)!]).toEqual([...segment]);
    const bare = insertSegment(new Uint8Array([0xff, 0xd8, ...SCAN]), segment);
    expect([...bare.slice(2, 4)]).toEqual([0xff, 0xe1]);
  });

  it('garde l’original si le navigateur ne sait pas compresser', async () => {
    const file = new File([new Uint8Array(4)], 'photo.jpg', { type: 'image/jpeg' });
    expect(await compressPhoto(file)).toBe(file);
  });
});
