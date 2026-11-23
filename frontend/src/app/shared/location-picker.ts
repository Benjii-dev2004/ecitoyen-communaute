import {
  Component, DestroyRef, ElementRef, afterNextRender, effect, inject, input, output, signal, viewChild,
} from '@angular/core';
import * as L from 'leaflet';
import { ensureLeafletCss } from './quartier-map';

export interface LatLngValue {
  lat: number;
  lng: number;
}

const PIN = L.divIcon({
  className: 'event-pin',
  html: '<span style="display:block;width:26px;height:26px;border-radius:50% 50% 50% 0;background:#e86a10;border:3px solid #fff;box-shadow:0 3px 8px rgb(0 0 0 / 35%);transform:rotate(-45deg)"></span>',
  iconSize: [26, 26],
  iconAnchor: [13, 28],
});

/** SEA-01 — lieu d'une séance : toucher la carte ou glisser le repère. En lecture seule sinon. */
@Component({
  selector: 'app-location-picker',
  styles: `
    :host { display: block; }
    .map { width: 100%; height: 240px; border-radius: var(--radius-m); overflow: hidden; background: #e9efe9; z-index: 0; }
    :host ::ng-deep .leaflet-container { font: inherit; }
  `,
  template: `<div #host class="map" role="application" [attr.aria-label]="label()"></div>`,
})
export class LocationPicker {
  readonly value = input<LatLngValue | null>(null);
  readonly center = input<LatLngValue | null>(null);
  readonly readonly = input(false);
  readonly label = input('');
  readonly picked = output<LatLngValue>();
  private readonly host = viewChild.required<ElementRef<HTMLDivElement>>('host');
  private readonly ready = signal(false);
  private map?: L.Map;
  private marker?: L.Marker;

  constructor() {
    afterNextRender(() => {
      ensureLeafletCss();
      const start = this.value() ?? this.center() ?? { lat: 13.5137, lng: 2.1098 };
      const locked = this.readonly();
      this.map = L.map(this.host().nativeElement, {
        center: [start.lat, start.lng],
        zoom: 16,
        attributionControl: true,
        dragging: !locked,
        scrollWheelZoom: false,
        touchZoom: !locked,
        doubleClickZoom: !locked,
      });
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap',
      }).addTo(this.map);
      if (!locked) this.map.on('click', (event: L.LeafletMouseEvent) => this.choose(event.latlng.lat, event.latlng.lng));
      this.ready.set(true);
      setTimeout(() => this.map?.invalidateSize(), 250);
    });
    effect(() => {
      const value = this.value();
      if (!this.ready() || !this.map) return;
      if (!value) return;
      if (!this.marker) {
        this.marker = L.marker([value.lat, value.lng], { icon: PIN, draggable: !this.readonly() }).addTo(this.map);
        this.marker.on('dragend', () => {
          const position = this.marker!.getLatLng();
          this.picked.emit({ lat: round(position.lat), lng: round(position.lng) });
        });
      } else {
        this.marker.setLatLng([value.lat, value.lng]);
      }
      this.map.panTo([value.lat, value.lng]);
    });
    effect(() => {
      const center = this.center();
      if (this.ready() && center && !this.value()) this.map?.setView([center.lat, center.lng], 16);
    });
    inject(DestroyRef).onDestroy(() => this.map?.remove());
  }

  private choose(lat: number, lng: number): void {
    this.picked.emit({ lat: round(lat), lng: round(lng) });
  }
}

function round(value: number): number {
  return Math.round(value * 1e6) / 1e6;
}
