import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, InjectionToken, computed, inject, signal } from '@angular/core';
import { TranslocoService } from '@jsverse/transloco';
import { Subject, firstValueFrom, last } from 'rxjs';
import { ReportIn } from '../api/models/report-in';
import { SeancesService } from '../api/services/seances.service';
import { SignalementsService } from '../api/services/signalements.service';
import { apiFailure } from './entry';
import { ImageType, MediaUploader } from './media-upload';
import { SessionStore } from './session';
import { Toaster } from './toaster';

interface Base {
  id: string;
  createdAt: number;
  attempts: number;
  nextTryAt: number;
}
export interface QueuedCheckin extends Base {
  kind: 'checkin';
  eventId: string;
  code: string;
  lat: number;
  lng: number;
  deviceTime: string;
}
export interface QueuedPhoto extends Base {
  kind: 'photo';
  eventId: string;
  purpose: 'BEFORE' | 'AFTER';
  blob: Blob;
  name: string;
  type: string;
}
/** P5 hors ligne : le signalement, puis sa photo. `reportId` est connu une fois créé. */
export interface QueuedReport extends Base {
  kind: 'report';
  key: string;
  report: ReportIn;
  blob: Blob;
  name: string;
  type: string;
  reportId?: string;
}
export interface QueuedConfirmation extends Base {
  kind: 'confirm';
  reportId: string;
  lat: number;
  lng: number;
}
export type QueuedItem = QueuedCheckin | QueuedPhoto | QueuedReport | QueuedConfirmation;

/** Séance ou signalement concerné : la page ouverte se met à jour après l'envoi. */
export function subjectOf(item: QueuedItem): string {
  if (item.kind === 'report') return item.reportId ?? item.key;
  if (item.kind === 'confirm') return item.reportId;
  return item.eventId;
}

/** Stockage de la file : IndexedDB sur l'appareil, mémoire si le navigateur le refuse. */
export interface QueueStore {
  all(): Promise<QueuedItem[]>;
  put(item: QueuedItem): Promise<void>;
  remove(id: string): Promise<void>;
}

export class MemoryQueueStore implements QueueStore {
  private readonly items = new Map<string, QueuedItem>();
  async all(): Promise<QueuedItem[]> {
    return [...this.items.values()];
  }
  async put(item: QueuedItem): Promise<void> {
    this.items.set(item.id, item);
  }
  async remove(id: string): Promise<void> {
    this.items.delete(id);
  }
}

const DB_NAME = 'ecitoyen-offline';
const STORE = 'queue';

export class IdbQueueStore implements QueueStore {
  private readonly db = new Promise<IDBDatabase>((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: 'id' });
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });

  private async run<T>(mode: IDBTransactionMode, action: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
    const db = await this.db;
    return new Promise((resolve, reject) => {
      const request = action(db.transaction(STORE, mode).objectStore(STORE));
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }

  all(): Promise<QueuedItem[]> {
    return this.run('readonly', (store) => store.getAll() as IDBRequest<QueuedItem[]>);
  }
  async put(item: QueuedItem): Promise<void> {
    await this.run('readwrite', (store) => store.put(item));
  }
  async remove(id: string): Promise<void> {
    await this.run('readwrite', (store) => store.delete(id));
  }
}

export const QUEUE_STORE = new InjectionToken<QueueStore>('Stockage de la file hors ligne', {
  providedIn: 'root',
  factory: () => (typeof indexedDB === 'undefined' ? new MemoryQueueStore() : new IdbQueueStore()),
});

/** Nouvel essai progressif : 30 s, 1 min, 2 min… jusqu'à 15 min. */
export function retryDelay(attempts: number): number {
  return Math.min(30_000 * 2 ** Math.max(0, attempts - 1), 15 * 60_000);
}

/** Réseau, serveur indisponible ou session à renouveler : on réessaiera. */
export function isRetryable(error: unknown): boolean {
  if (!(error instanceof HttpErrorResponse)) return true;
  return error.status === 0 || error.status === 401 || error.status === 408 || error.status === 429 || error.status >= 500;
}

const FLUSH_EVERY_MS = 30_000;

/**
 * B14, SEA-05 — file d'attente hors ligne des présences, des photos de séance, des signalements
 * avec leur photo et des confirmations : elle survit à la fermeture de l'application et se vide
 * seule au retour du réseau. Les dons et les validations n'y passent jamais.
 */
@Injectable({ providedIn: 'root' })
export class OfflineQueue {
  private readonly store = inject(QUEUE_STORE);
  private readonly seances = inject(SeancesService);
  private readonly signalements = inject(SignalementsService);
  private readonly uploader = inject(MediaUploader);
  private readonly session = inject(SessionStore);
  private readonly toaster = inject(Toaster);
  private readonly transloco = inject(TranslocoService);
  readonly items = signal<QueuedItem[]>([]);
  readonly pending = computed(() => this.items().length);
  readonly reports = computed(() => this.items().filter((item): item is QueuedReport => item.kind === 'report'));
  /** Émet l'identifiant de la séance ou du signalement dont un élément vient d'être traité. */
  readonly synced = new Subject<string>();
  private flushing = false;
  private started = false;

  /** Au démarrage de l'application : relit la file et l'envoie dès que possible. */
  start(): void {
    if (this.started || typeof window === 'undefined') return;
    this.started = true;
    window.addEventListener('online', () => void this.flush(true));
    setInterval(() => void this.flush(), FLUSH_EVERY_MS);
    void this.reload().then(() => this.flush());
  }

  pendingFor(subject: string): QueuedItem[] {
    return this.items().filter((item) => subjectOf(item) === subject);
  }

  async addCheckin(data: Pick<QueuedCheckin, 'eventId' | 'code' | 'lat' | 'lng' | 'deviceTime'>): Promise<void> {
    await this.add({ ...data, kind: 'checkin', ...this.fresh() });
  }

  async addPhoto(eventId: string, purpose: 'BEFORE' | 'AFTER', file: File): Promise<void> {
    await this.add({ kind: 'photo', eventId, purpose, blob: file, name: file.name, type: file.type, ...this.fresh() });
  }

  /** P5 — signalement et photo gardés sur l'appareil ; la même clé évite tout doublon. */
  async addReport(key: string, report: ReportIn, photo: File, reportId?: string): Promise<void> {
    await this.add({ kind: 'report', key, report, reportId, blob: photo, name: photo.name, type: photo.type, ...this.fresh() });
  }

  async addConfirmation(reportId: string, lat: number, lng: number): Promise<void> {
    await this.add({ kind: 'confirm', reportId, lat, lng, ...this.fresh() });
  }

  /** Envoie ce qui est dû. `force` ignore le délai d'attente (retour du réseau). */
  async flush(force = false): Promise<void> {
    if (this.flushing || !this.items().length) return;
    if (typeof navigator !== 'undefined' && navigator.onLine === false) return;
    this.flushing = true;
    try {
      await this.session.ready();
      if (!this.session.token()) await firstValueFrom(this.session.refresh());
      if (!this.session.token()) return;
      const now = Date.now();
      for (const item of this.items()) {
        if (force || item.nextTryAt <= now) await this.send(item);
      }
    } finally {
      this.flushing = false;
    }
  }

  private fresh(): Pick<Base, 'id' | 'createdAt' | 'attempts' | 'nextTryAt'> {
    const now = Date.now();
    return { id: `${now}-${Math.random().toString(36).slice(2, 10)}`, createdAt: now, attempts: 0, nextTryAt: now };
  }

  private async reload(): Promise<void> {
    try {
      this.items.set(await this.store.all());
    } catch {
      this.items.set([]);
    }
  }

  private async add(item: QueuedItem): Promise<void> {
    this.items.update((items) => [...items, item]);
    await this.store.put(item).catch(() => undefined);
  }

  private async drop(item: QueuedItem): Promise<void> {
    this.items.update((items) => items.filter((other) => other.id !== item.id));
    await this.store.remove(item.id).catch(() => undefined);
    this.synced.next(subjectOf(item));
  }

  private async send(item: QueuedItem): Promise<void> {
    try {
      const message = await this.sendItem(item);
      await this.drop(item);
      this.toaster.show(message);
    } catch (error) {
      if (isRetryable(error)) {
        // Version à jour : un signalement créé avant la coupure garde son identifiant.
        const current = this.items().find((other) => other.id === item.id) ?? item;
        const attempts = current.attempts + 1;
        const next = { ...current, attempts, nextTryAt: Date.now() + retryDelay(attempts) };
        this.items.update((items) => items.map((other) => (other.id === item.id ? next : other)));
        await this.store.put(next).catch(() => undefined);
        return;
      }
      const failure = apiFailure(error);
      await this.drop(item);
      if (failure.code === 'ALREADY_CHECKED_IN' || failure.code === 'REPORT_PHOTO_DONE') {
        this.toaster.show(this.transloco.translate(item.kind === 'checkin' ? 'offline.checkinSent' : 'offline.reportSent'));
      } else {
        this.toaster.show(failure.message ?? this.transloco.translate('offline.failed'));
      }
    }
  }

  private sendItem(item: QueuedItem): Promise<string> {
    switch (item.kind) {
      case 'checkin':
        return this.sendCheckin(item);
      case 'photo':
        return this.sendPhoto(item);
      case 'report':
        return this.sendReport(item);
      case 'confirm':
        return this.sendConfirmation(item);
    }
  }

  private async sendCheckin(item: QueuedCheckin): Promise<string> {
    await firstValueFrom(
      this.seances.checkInToEvent({
        event_id: item.eventId,
        body: { code: item.code, lat: item.lat, lng: item.lng, offline: true, deviceTime: item.deviceTime },
      }),
    );
    return this.transloco.translate('offline.checkinSent');
  }

  private async sendPhoto(item: QueuedPhoto): Promise<string> {
    const file = new File([item.blob], item.name, { type: item.type as ImageType });
    const step = await firstValueFrom(
      this.uploader
        .upload(file, { purpose: item.purpose, targetKind: 'event', targetId: item.eventId })
        .pipe(last()),
    );
    if (step.step === 'done' && step.media.status === 'REJECTED') {
      return step.media.rejectionMessage ?? this.transloco.translate('offline.failed');
    }
    return this.transloco.translate('offline.photoSent');
  }

  private async sendReport(item: QueuedReport): Promise<string> {
    let reportId = item.reportId;
    if (!reportId) {
      const created = await firstValueFrom(
        this.signalements.createReport({ 'Idempotency-Key': item.key, body: item.report }),
      );
      reportId = created.id;
      // Créé : si la photo échoue, le prochain essai n'envoie plus que la photo.
      const next = { ...item, reportId };
      this.items.update((items) => items.map((other) => (other.id === item.id ? next : other)));
      await this.store.put(next).catch(() => undefined);
      item = next;
    }
    const file = new File([item.blob], item.name, { type: item.type as ImageType });
    const step = await firstValueFrom(
      this.uploader.upload(file, { purpose: 'REPORT', targetKind: 'report', targetId: reportId }).pipe(last()),
    );
    if (step.step === 'done' && step.media.status === 'REJECTED') {
      return step.media.rejectionMessage ?? this.transloco.translate('offline.failed');
    }
    return this.transloco.translate('offline.reportSent');
  }

  private async sendConfirmation(item: QueuedConfirmation): Promise<string> {
    await firstValueFrom(
      this.signalements.confirmReport({ report_id: item.reportId, body: { lat: item.lat, lng: item.lng } }),
    );
    return this.transloco.translate('offline.confirmSent');
  }
}
