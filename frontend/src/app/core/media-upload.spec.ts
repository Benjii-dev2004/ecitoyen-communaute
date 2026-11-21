import { afterEach, describe, expect, it, vi } from 'vitest';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { MediaUploader, UploadStep } from './media-upload';

const media = (status: string, extra: Record<string, unknown> = {}) => ({
  id: 'm1', purpose: 'AFTER', status, url: null, thumbUrl: null, width: null, height: null,
  rejectionCode: null, rejectionMessage: null, ...extra,
});

describe('B16 — envoi d’une photo', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    vi.useRealTimers();
  });

  it('demande l’adresse, envoie au stockage, confirme puis suit le traitement jusqu’au refus', () => {
    vi.useFakeTimers();
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const http = TestBed.inject(HttpTestingController);
    const steps: UploadStep[] = [];
    const file = new File([new Uint8Array(10)], 'photo.jpg', { type: 'image/jpeg' });
    TestBed.inject(MediaUploader)
      .upload(file, { purpose: 'AFTER', targetKind: 'project', targetId: 'p1' })
      .subscribe((step) => steps.push(step));

    const ask = http.expectOne('/api/v1/media/uploads');
    expect(ask.request.body).toEqual({ purpose: 'AFTER', targetKind: 'project', targetId: 'p1', mimeType: 'image/jpeg', sizeBytes: 10 });
    ask.flush({
      media: media('PENDING_UPLOAD'), upload: { url: 'http://stockage.test/private', fields: { key: 'originals/m1' } },
      maxBytes: 10_485_760, expiresIn: 900,
    });
    const sent = http.expectOne('http://stockage.test/private');
    expect(sent.request.headers.has('Authorization')).toBe(false);
    expect((sent.request.body as FormData).get('key')).toBe('originals/m1');
    sent.flush('');
    http.expectOne('/api/v1/media/m1/confirm').flush(media('PROCESSING'));
    expect(steps.map((step) => step.step)).toEqual(['sending', 'processing']);

    vi.advanceTimersByTime(1500);
    http.expectOne('/api/v1/media/m1').flush(media('PROCESSING'));
    vi.advanceTimersByTime(1500);
    http.expectOne('/api/v1/media/m1').flush(
      media('REJECTED', { rejectionCode: 'PHOTO_ALREADY_USED', rejectionMessage: 'Photo déjà utilisée.' }),
    );
    const last = steps.at(-1);
    expect(last?.step).toBe('done');
    expect(last && 'media' in last ? last.media.rejectionCode : null).toBe('PHOTO_ALREADY_USED');
  });

  it('s’arrête tout de suite si le média est déjà prêt', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const http = TestBed.inject(HttpTestingController);
    const steps: UploadStep[] = [];
    const file = new File([new Uint8Array(4)], 'photo.png', { type: 'image/png' });
    TestBed.inject(MediaUploader)
      .upload(file, { purpose: 'COVER', targetKind: 'project', targetId: 'p1' })
      .subscribe((step) => steps.push(step));
    http.expectOne('/api/v1/media/uploads').flush({
      media: media('PENDING_UPLOAD'), upload: { url: 'http://stockage.test/private', fields: {} }, maxBytes: 1, expiresIn: 900,
    });
    http.expectOne('http://stockage.test/private').flush('');
    http.expectOne('/api/v1/media/m1/confirm').flush(media('READY'));
    expect(steps.map((step) => step.step)).toEqual(['sending', 'done']);
  });
});
