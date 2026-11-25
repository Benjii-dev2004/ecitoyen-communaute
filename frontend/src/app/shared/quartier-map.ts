import {
  Component, DestroyRef, ElementRef, afterNextRender, effect, inject, input, output, signal, viewChild,
} from '@angular/core';
import * as L from 'leaflet';
import { MapQuartier } from '../api/models/map-quartier';

/** Centre de Niamey, ville pilote (A1). */
const NIAMEY: L.LatLngTuple = [13.5137, 2.1098];
/** Charte A11.1 : 5 paliers du rouge au vert ; gris pour un quartier pas encore classé. */
export const SCORE_COLORS = ['#c62828', '#e4572e', '#d99a06', '#6aa84f', '#0f8a3c'];
export const UNRANKED_COLOR = '#7b8791';
const CSS_ID = 'leaflet-css';

export function ensureLeafletCss(): void {
  if (document.getElementById(CSS_ID)) return;
  const link = document.createElement('link');
  link.id = CSS_ID;
  link.rel = 'stylesheet';
  link.href = '/vendor/leaflet/leaflet.css';
  document.head.appendChild(link);
}

/** Point affiché sur la carte (signalement…) : couleur selon son état, nom au survol. */
export interface MapMarker {
  id: string;
  lat: number;
  lng: number;
  color: string;
  label: string;
}

/** Zone visible : ouest, sud, est, nord. */
export type MapBounds = [number, number, number, number];

export function quartierColor(quartier: MapQuartier): string {
  return quartier.scoreLevel ? SCORE_COLORS[quartier.scoreLevel - 1] : UNRANKED_COLOR;
}

/**
 * QRT-07 — carte Leaflet + fonds OpenStreetMap (B1). Chargée uniquement avec l'onglet Carte.
 * Toucher un quartier le sélectionne ; la page affiche alors sa fiche rapide.
 */
@Component({
  selector: 'app-quartier-map',
  styles: `
    :host { display: block; position: relative; }
    .map { width: 100%; height: 100%; min-height: 320px; background: #e9efe9; }
    :host ::ng-deep .leaflet-container { font: inherit; }
    :host ::ng-deep .leaflet-tooltip { font-weight: 700; border-radius: 10px; }
  `,
  template: `<div #host class="map" [attr.aria-label]="label()" role="region"></div>`,
})
export class QuartierMap {
  readonly quartiers = input.required<MapQuartier[]>();
  readonly focus = input<string | null>(null);
  readonly label = input('');
  readonly picked = output<MapQuartier>();
  readonly markers = input<MapMarker[]>([]);
  readonly markerPicked = output<string>();
  /** Émise après chaque déplacement : la page charge ce qui est visible (SIG-04). */
  readonly moved = output<MapBounds>();
  private readonly host = viewChild.required<ElementRef<HTMLDivElement>>('host');
  private readonly ready = signal(false);
  private readonly destroyRef = inject(DestroyRef);
  private map?: L.Map;
  private layer?: L.FeatureGroup;
  private shapes = new Map<string, L.Path>();
  private me?: L.CircleMarker;
  private pins?: L.LayerGroup;
  private drawnMarkers = '';
  private active?: string;

  constructor() {
    afterNextRender(() => {
      ensureLeafletCss();
      // La molette fait défiler la page ; elle ne zoome qu'après un toucher sur la carte.
      const map = L.map(this.host().nativeElement, {
        zoomControl: true,
        attributionControl: true,
        scrollWheelZoom: false,
      });
      map.on('click', () => map.scrollWheelZoom.enable());
      map.on('mouseout', () => map.scrollWheelZoom.disable());
      map.on('moveend', () => {
        const bounds = map.getBounds();
        this.moved.emit([bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()]);
      });
      // Les points restent au-dessus des quartiers, quel que soit l'ordre de chargement.
      map.createPane('pins').style.zIndex = '450';
      map.setView(NIAMEY, 12);
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(map);
      this.map = map;
      this.layer = L.featureGroup().addTo(map);
      this.pins = L.layerGroup().addTo(map);
      const resize = new ResizeObserver(() => map.invalidateSize());
      resize.observe(this.host().nativeElement);
      this.destroyRef.onDestroy(() => {
        resize.disconnect();
        map.remove();
      });
      this.ready.set(true);
    });
    effect(() => {
      if (this.ready()) this.draw(this.quartiers(), this.focus());
    });
    effect(() => {
      if (this.ready()) this.drawMarkers(this.markers());
    });
  }

  /** Affiche la position de la personne (jamais envoyée au serveur ici). */
  showPosition(lat: number, lng: number): void {
    if (!this.map) return;
    this.me?.remove();
    this.me = L.circleMarker([lat, lng], {
      radius: 9, color: '#fff', weight: 3, fillColor: '#1565c0', fillOpacity: 1,
    }).addTo(this.map);
    this.map.flyTo([lat, lng], 15, { duration: 0.8 });
  }

  private drawMarkers(markers: MapMarker[]): void {
    if (!this.pins) return;
    // Mêmes points après un déplacement : rien à redessiner (pas de clignotement, toucher fiable).
    const drawn = markers.map((marker) => `${marker.id}:${marker.color}`).join('|');
    if (drawn === this.drawnMarkers) return;
    this.drawnMarkers = drawn;
    this.pins.clearLayers();
    for (const marker of markers) {
      L.circleMarker([marker.lat, marker.lng], {
        pane: 'pins', radius: 9, color: '#fff', weight: 3, fillColor: marker.color, fillOpacity: 1,
      })
        .bindTooltip(marker.label, { direction: 'top' })
        .on('click', () => this.markerPicked.emit(marker.id))
        .addTo(this.pins);
    }
  }

  private draw(quartiers: MapQuartier[], focus: string | null): void {
    if (!this.map || !this.layer) return;
    this.layer.clearLayers();
    this.shapes.clear();
    for (const quartier of quartiers) {
      const shape = this.shape(quartier);
      if (!shape) continue;
      shape.bindTooltip(quartier.name, { direction: 'top', sticky: true });
      shape.on('click', () => this.pick(quartier));
      shape.addTo(this.layer);
      this.shapes.set(quartier.slug, shape);
    }
    const target = focus ? quartiers.find((quartier) => quartier.slug === focus) : undefined;
    if (target) {
      this.pick(target);
      const shape = this.shapes.get(target.slug);
      if (shape && 'getBounds' in shape) this.map.fitBounds((shape as L.Polygon).getBounds(), { maxZoom: 16 });
      else if (target.center) this.map.setView([target.center.lat, target.center.lng], 15);
    } else if (this.layer.getLayers().length) {
      this.map.fitBounds(this.layer.getBounds(), { padding: [24, 24], maxZoom: 14 });
    }
  }

  private shape(quartier: MapQuartier): L.Path | null {
    const color = quartierColor(quartier);
    const style: L.PathOptions = {
      color,
      weight: 2,
      fillColor: color,
      fillOpacity: 0.38,
      dashArray: quartier.state === 'CONSTITUTION' ? '6 6' : undefined,
    };
    if (quartier.polygons?.length) {
      const rings = quartier.polygons.map((polygon) =>
        polygon.map((ring) => ring.map(([lng, lat]) => [lat, lng] as L.LatLngTuple)),
      );
      return L.polygon(rings, style);
    }
    if (quartier.center) return L.circleMarker([quartier.center.lat, quartier.center.lng], { ...style, radius: 12 });
    return null;
  }

  private pick(quartier: MapQuartier): void {
    if (this.active) this.shapes.get(this.active)?.setStyle({ weight: 2, fillOpacity: 0.38 });
    this.active = quartier.slug;
    const shape = this.shapes.get(quartier.slug);
    shape?.setStyle({ weight: 4, fillOpacity: 0.6 });
    shape?.bringToFront();
    this.picked.emit(quartier);
  }
}
