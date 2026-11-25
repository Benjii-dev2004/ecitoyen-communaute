import { Component, DestroyRef, inject, input, output, signal } from '@angular/core';
import { IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { alertCircle, cameraOutline, checkmarkCircle, cloudOfflineOutline } from 'ionicons/icons';
import { MediaOut } from '../api/models/media-out';
import { PhotoOut } from '../api/models/photo-out';
import { apiFailure } from '../core/entry';
import { MediaUploader, checkPhoto } from '../core/media-upload';
import { OfflineQueue } from '../core/offline-queue';
import { compressPhoto } from '../core/photo-compress';

type Purpose = 'COVER' | 'BEFORE' | 'AFTER' | 'REPORT';
interface Pending {
  key: number;
  preview: string;
  state: 'sending' | 'processing' | 'queued' | 'failed';
  message?: string;
}

/**
 * B16 — ajout de photos à un projet, une séance ou un signalement : aperçu immédiat, envoi direct au stockage, puis l'état
 * du traitement (prête, ou refusée avec son motif, par exemple « photo déjà utilisée »).
 */
@Component({
  selector: 'app-photo-picker',
  imports: [IonIcon, TranslocoDirective],
  styles: `
    :host { display: block; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); gap: 10px; }
    .tile {
      position: relative; aspect-ratio: 1; border-radius: 14px; overflow: hidden; background: var(--line);
      animation: pop 0.35s cubic-bezier(0.3, 1.4, 0.5, 1) both;
    }
    .tile img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .tile.busy img { filter: saturate(0.4) brightness(0.8); }
    .tile .state {
      position: absolute; inset: auto 6px 6px auto; display: grid; place-items: center;
      width: 26px; height: 26px; border-radius: 50%; background: #fff; color: var(--green-700); font-size: 18px;
    }
    .tile .spin {
      position: absolute; inset: 0; margin: auto; width: 28px; height: 28px; border-radius: 50%;
      border: 3px solid rgb(255 255 255 / 45%); border-top-color: #fff; animation: spin 0.8s linear infinite;
    }
    .tile.failed { outline: 2px solid var(--danger); }
    .tile.failed .state { color: var(--danger); }
    .add {
      display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px;
      aspect-ratio: 1; border-radius: 14px; border: 2px dashed var(--green-300); background: var(--green-50);
      color: var(--green-700); font: inherit; font-weight: 700; font-size: 13px; cursor: pointer; text-align: center;
      padding: 6px;
    }
    .add ion-icon { font-size: 26px; }
    .add:active { transform: scale(0.96); }
    input { position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none; }
    .alert {
      display: flex; gap: 8px; align-items: flex-start; margin-top: 10px; padding: 10px 12px; border-radius: 12px;
      background: #fdecec; color: #8e1c1c; font-weight: 600; font-size: 14px; animation: shake 0.4s ease both;
    }
    .alert ion-icon { font-size: 18px; flex-shrink: 0; }
    .hint { margin-top: 8px; color: var(--ink-2); font-size: 14px; }
  `,
  template: `
    <ng-container *transloco="let t; read: 'photos'">
      <div class="grid">
        @for (photo of photos(); track photo.id) {
          <a class="tile" [href]="photo.url" target="_blank" rel="noopener" [attr.aria-label]="t('open')">
            <img [src]="photo.thumbUrl" alt="" loading="lazy" />
          </a>
        }
        @for (item of pending(); track item.key) {
          <div class="tile" [class.busy]="item.state !== 'failed'" [class.failed]="item.state === 'failed'">
            <img [src]="item.preview" alt="" />
            @if (item.state === 'failed') {
              <span class="state"><ion-icon name="alert-circle" aria-hidden="true" /></span>
            } @else if (item.state === 'queued') {
              <span class="state"><ion-icon name="cloud-offline-outline" aria-hidden="true" /></span>
            } @else {
              <span class="spin" aria-hidden="true"></span>
            }
          </div>
        }
        @if (canAdd()) {
          <label class="add">
            <ion-icon name="camera-outline" aria-hidden="true" />{{ t('add') }}
            <input type="file" accept="image/jpeg,image/png,image/webp" (change)="pick($event)" />
          </label>
        }
      </div>
      @for (item of pending(); track item.key) {
        @if (item.state === 'failed') {
          <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ item.message }}</p>
        } @else {
          <p class="hint" role="status">{{ t(item.state) }}</p>
        }
      }
    </ng-container>
  `,
})
export class PhotoPicker {
  private readonly uploader = inject(MediaUploader);
  private readonly queue = inject(OfflineQueue);
  private readonly transloco = inject(TranslocoService);
  readonly targetKind = input<'project' | 'event' | 'report'>('project');
  readonly targetId = input.required<string>();
  readonly purpose = input.required<Purpose>();
  readonly photos = input<PhotoOut[]>([]);
  readonly canAdd = input(true);
  readonly added = output<MediaOut>();
  readonly pending = signal<Pending[]>([]);
  private counter = 0;
  private readonly previews = new Set<string>();

  constructor() {
    addIcons({ alertCircle, cameraOutline, checkmarkCircle, cloudOfflineOutline });
    inject(DestroyRef).onDestroy(() => this.previews.forEach((url) => URL.revokeObjectURL(url)));
  }

  async pick(event: Event): Promise<void> {
    const field = event.target as HTMLInputElement;
    const file = field.files?.[0];
    field.value = '';
    if (!file) return;
    const key = ++this.counter;
    const preview = URL.createObjectURL(file);
    this.previews.add(preview);
    const problem = checkPhoto(file);
    if (problem) {
      this.pending.update((items) => [
        ...items.filter((item) => item.state !== 'failed'),
        { key, preview, state: 'failed', message: this.transloco.translate(`photos.${problem}`) },
      ]);
      return;
    }
    this.pending.update((items) => [...items.filter((item) => item.state !== 'failed'), { key, preview, state: 'sending' }]);
    const light = await compressPhoto(file);
    this.uploader.upload(light, { purpose: this.purpose(), targetKind: this.targetKind(), targetId: this.targetId() }).subscribe({
      next: (step) => {
        if (step.step === 'processing') this.set(key, { state: 'processing' });
        if (step.step !== 'done') return;
        if (step.media.status === 'READY') {
          this.pending.update((items) => items.filter((item) => item.key !== key));
          this.added.emit(step.media);
        } else {
          const fallback = step.media.status === 'PROCESSING' ? 'photos.slow' : 'photos.failed';
          const message: string = step.media.rejectionMessage || this.transloco.translate<string>(fallback);
          this.set(key, { state: 'failed', message });
        }
      },
      error: (error: unknown) => {
        const failure = apiFailure(error);
        // B14 : sans réseau, une photo de séance attend sur l'appareil.
        if (failure.code === 'OFFLINE' && this.targetKind() === 'event' && this.purpose() !== 'COVER') {
          void this.queue.addPhoto(this.targetId(), this.purpose() as 'BEFORE' | 'AFTER', light);
          this.set(key, { state: 'queued' });
          return;
        }
        this.set(key, { state: 'failed', message: failure.message || this.transloco.translate<string>('photos.failed') });
      },
    });
  }

  private set(key: number, change: Partial<Pending>): void {
    this.pending.update((items) => items.map((item) => (item.key === key ? { ...item, ...change } : item)));
  }
}
