/**
 * B14 — photo allégée sur le téléphone avant l'envoi (1 600 px, qualité 0,7). Une photo JPEG garde
 * sa date et sa position (bloc EXIF), dont le serveur a besoin pour le contrôle B8 : c'est pourquoi
 * elle reste en JPEG ; le serveur la convertit ensuite en WebP et retire ces données.
 */
export const COMPRESS_MAX_SIDE = 1600;
export const COMPRESS_QUALITY = 0.7;
const ORIENTATION_TAG = 0x0112;
const EXIF_HEADER = [0x45, 0x78, 0x69, 0x66, 0x00, 0x00];

/** Bloc EXIF (APP1) d'un JPEG, marqueur compris, ou null. */
export function exifSegment(jpeg: Uint8Array): Uint8Array | null {
  if (jpeg.length < 4 || jpeg[0] !== 0xff || jpeg[1] !== 0xd8) return null;
  let offset = 2;
  while (offset + 4 <= jpeg.length && jpeg[offset] === 0xff) {
    const marker = jpeg[offset + 1];
    if (marker === 0xda) return null;
    const size = (jpeg[offset + 2] << 8) | jpeg[offset + 3];
    if (marker === 0xe1 && EXIF_HEADER.every((byte, index) => jpeg[offset + 4 + index] === byte)) {
      return jpeg.slice(offset, offset + 2 + size);
    }
    offset += 2 + size;
  }
  return null;
}

/** L'image est déjà redressée par le navigateur : l'orientation EXIF repasse à « normale ». */
export function uprightExif(segment: Uint8Array): Uint8Array {
  const copy = segment.slice();
  const view = new DataView(copy.buffer, copy.byteOffset, copy.byteLength);
  const tiff = 10;
  if (copy.length < tiff + 8) return copy;
  const order = view.getUint16(tiff);
  if (order !== 0x4949 && order !== 0x4d4d) return copy;
  const little = order === 0x4949;
  const ifd = tiff + view.getUint32(tiff + 4, little);
  if (ifd + 2 > copy.length) return copy;
  const entries = view.getUint16(ifd, little);
  for (let index = 0; index < entries; index++) {
    const entry = ifd + 2 + index * 12;
    if (entry + 12 > copy.length) break;
    if (view.getUint16(entry, little) === ORIENTATION_TAG) {
      view.setUint16(entry + 8, 1, little);
      break;
    }
  }
  return copy;
}

/** Replace le bloc EXIF dans le JPEG recompressé, après l'en-tête JFIF. */
export function insertSegment(jpeg: Uint8Array, segment: Uint8Array): Uint8Array {
  let position = 2;
  if (jpeg[2] === 0xff && jpeg[3] === 0xe0) position = 4 + ((jpeg[4] << 8) | jpeg[5]);
  const result = new Uint8Array(jpeg.length + segment.length);
  result.set(jpeg.subarray(0, position), 0);
  result.set(segment, position);
  result.set(jpeg.subarray(position), position + segment.length);
  return result;
}

function toBlob(canvas: HTMLCanvasElement, type: string): Promise<Blob | null> {
  return new Promise((resolve) => canvas.toBlob(resolve, type, COMPRESS_QUALITY));
}

/** Version légère de la photo ; l'original si le navigateur ne sait pas faire mieux. */
export async function compressPhoto(file: File): Promise<File> {
  if (typeof createImageBitmap !== 'function') return file;
  try {
    const bitmap = await createImageBitmap(file);
    const ratio = Math.min(1, COMPRESS_MAX_SIDE / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(bitmap.width * ratio);
    canvas.height = Math.round(bitmap.height * ratio);
    canvas.getContext('2d')?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const isJpeg = file.type === 'image/jpeg';
    const blob = await toBlob(canvas, isJpeg ? 'image/jpeg' : 'image/webp');
    if (!blob || blob.size >= file.size) return file;
    if (!isJpeg) return new File([blob], file.name, { type: blob.type });
    const exif = exifSegment(new Uint8Array(await file.arrayBuffer()));
    if (!exif) return new File([blob], file.name, { type: 'image/jpeg' });
    const merged = insertSegment(new Uint8Array(await blob.arrayBuffer()), uprightExif(exif));
    if (merged.length >= file.size) return file;
    return new File([merged.slice().buffer], file.name, { type: 'image/jpeg' });
  } catch {
    return file;
  }
}
