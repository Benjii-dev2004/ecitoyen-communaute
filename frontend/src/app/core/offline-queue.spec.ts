import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { TranslocoService } from '@jsverse/transloco';
import { of, throwError } from 'rxjs';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { SeancesService } from '../api/services/seances.service';
import { SignalementsService } from '../api/services/signalements.service';
import { MediaUploader } from './media-upload';
import { MemoryQueueStore, OfflineQueue, QUEUE_STORE, isRetryable, retryDelay } from './offline-queue';
import { SessionStore } from './session';
import { Toaster } from './toaster';

const checkin = { eventId: 'e1', code: '123456', lat: 13.5, lng: 2.1, deviceTime: '2026-11-22T08:00:00.000Z' };
const failure = (status: number, code = 'X') =>
  new HttpErrorResponse({ status, error: { error: { code, message: `Erreur ${code}`, details: [] } } });

describe('SEA-05, B14 — file d’attente hors ligne', () => {
  let store: MemoryQueueStore;
  let queue: OfflineQueue;
  const checkInToEvent = vi.fn();
  const upload = vi.fn();
  const createReport = vi.fn();
  const confirmReport = vi.fn();
  let token: string | null;

  beforeEach(() => {
    vi.clearAllMocks();
    token = 'jeton';
    store = new MemoryQueueStore();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        { provide: QUEUE_STORE, useValue: store },
        { provide: SeancesService, useValue: { checkInToEvent } },
        { provide: SignalementsService, useValue: { createReport, confirmReport } },
        { provide: MediaUploader, useValue: { upload } },
        { provide: SessionStore, useValue: { ready: async () => undefined, token: () => token, refresh: () => of(false) } },
        { provide: TranslocoService, useValue: { translate: (key: string) => key } },
      ],
    });
    queue = TestBed.inject(OfflineQueue);
  });

  it('envoie la présence avec l’heure déclarée, puis la retire', async () => {
    checkInToEvent.mockReturnValue(of({}));
    const synced: string[] = [];
    queue.synced.subscribe((id) => synced.push(id));
    await queue.addCheckin(checkin);
    expect(await store.all()).toHaveLength(1);
    await queue.flush();
    expect(checkInToEvent).toHaveBeenCalledWith({
      event_id: 'e1',
      body: { code: '123456', lat: 13.5, lng: 2.1, offline: true, deviceTime: checkin.deviceTime },
    });
    expect(queue.pending()).toBe(0);
    expect(await store.all()).toHaveLength(0);
    expect(synced).toEqual(['e1']);
    expect(TestBed.inject(Toaster).message()).toBe('offline.checkinSent');
  });

  it('sans réseau, garde la présence et réessaie plus tard', async () => {
    checkInToEvent.mockReturnValue(throwError(() => failure(0)));
    await queue.addCheckin(checkin);
    await queue.flush();
    expect(queue.pending()).toBe(1);
    expect(queue.items()[0].attempts).toBe(1);
    expect(queue.items()[0].nextTryAt).toBeGreaterThan(Date.now());
    await queue.flush();
    expect(checkInToEvent).toHaveBeenCalledTimes(1); // pas avant le délai
    await queue.flush(true);
    expect(checkInToEvent).toHaveBeenCalledTimes(2); // le retour du réseau force l'envoi
  });

  it('un refus définitif est retiré et expliqué', async () => {
    checkInToEvent.mockReturnValue(throwError(() => failure(422, 'CHECKIN_TOO_FAR')));
    await queue.addCheckin(checkin);
    await queue.flush();
    expect(queue.pending()).toBe(0);
    expect(TestBed.inject(Toaster).message()).toBe('Erreur CHECKIN_TOO_FAR');
  });

  it('une présence déjà enregistrée compte comme envoyée', async () => {
    checkInToEvent.mockReturnValue(throwError(() => failure(409, 'ALREADY_CHECKED_IN')));
    await queue.addCheckin(checkin);
    await queue.flush();
    expect(queue.pending()).toBe(0);
    expect(TestBed.inject(Toaster).message()).toBe('offline.checkinSent');
  });

  it('attend une session avant d’envoyer', async () => {
    token = null;
    await queue.addCheckin(checkin);
    await queue.flush();
    expect(checkInToEvent).not.toHaveBeenCalled();
    expect(queue.pending()).toBe(1);
  });

  it('envoie une photo en attente et signale un refus', async () => {
    upload.mockReturnValue(of({ step: 'done', media: { status: 'REJECTED', rejectionMessage: 'Photo déjà utilisée.' } }));
    await queue.addPhoto('e1', 'AFTER', new File([new Uint8Array(3)], 'a.jpg', { type: 'image/jpeg' }));
    await queue.flush();
    expect(upload.mock.calls[0][1]).toEqual({ purpose: 'AFTER', targetKind: 'event', targetId: 'e1' });
    expect(queue.pending()).toBe(0);
    expect(TestBed.inject(Toaster).message()).toBe('Photo déjà utilisée.');
  });

  it('P5 hors ligne : crée le signalement avec sa clé, puis envoie sa photo', async () => {
    const report = { category: 'DECHETS' as const, description: '', lat: 13.5, lng: 2.1 };
    const photo = new File([new Uint8Array(3)], 'tas.jpg', { type: 'image/jpeg' });
    createReport.mockReturnValue(of({ id: 'r1' }));
    upload.mockReturnValueOnce(throwError(() => failure(0)));
    const synced: string[] = [];
    queue.synced.subscribe((id) => synced.push(id));
    await queue.addReport('cle-1', report, photo);
    await queue.flush();
    expect(createReport).toHaveBeenCalledWith({ 'Idempotency-Key': 'cle-1', body: report });
    // Photo coupée en route : le signalement est créé, seul l'envoi de la photo sera rejoué.
    expect(queue.pending()).toBe(1);
    expect((await store.all())[0]).toMatchObject({ kind: 'report', reportId: 'r1' });
    upload.mockReturnValue(of({ step: 'done', media: { status: 'READY' } }));
    await queue.flush(true);
    expect(createReport).toHaveBeenCalledTimes(1);
    expect(upload.mock.calls[1][1]).toEqual({ purpose: 'REPORT', targetKind: 'report', targetId: 'r1' });
    expect(queue.pending()).toBe(0);
    expect(synced).toEqual(['r1']);
    expect(TestBed.inject(Toaster).message()).toBe('offline.reportSent');
  });

  it('confirmation hors ligne envoyée avec la position du moment', async () => {
    confirmReport.mockReturnValue(of({}));
    await queue.addConfirmation('r1', 13.5, 2.1);
    expect(queue.pendingFor('r1')).toHaveLength(1);
    await queue.flush();
    expect(confirmReport).toHaveBeenCalledWith({ report_id: 'r1', body: { lat: 13.5, lng: 2.1 } });
    expect(TestBed.inject(Toaster).message()).toBe('offline.confirmSent');
  });

  it('nouvel essai progressif, plafonné à 15 min', () => {
    expect(retryDelay(1)).toBe(30_000);
    expect(retryDelay(2)).toBe(60_000);
    expect(retryDelay(20)).toBe(900_000);
    expect(isRetryable(failure(0))).toBe(true);
    expect(isRetryable(failure(503))).toBe(true);
    expect(isRetryable(failure(422))).toBe(false);
  });
});
