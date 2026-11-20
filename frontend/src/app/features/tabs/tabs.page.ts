import { Component, ElementRef, inject } from '@angular/core';
import { IonIcon, IonLabel, IonTabBar, IonTabButton, IonTabs } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { add, home, homeOutline, map, mapOutline, person, personOutline, podium, podiumOutline } from 'ionicons/icons';

type ScrollableContent = HTMLElement & { scrollToTop(duration?: number): Promise<void> };

/** Barre d'onglets A11.3 : Accueil · Carte · Agir (+) · Classement · Moi. */
@Component({
  selector: 'app-tabs',
  imports: [IonTabs, IonTabBar, IonTabButton, IonIcon, IonLabel, TranslocoDirective],
  template: `
    <ion-tabs *transloco="let t" (ionTabsDidChange)="current = $event.tab">
      <ion-tab-bar slot="bottom" [attr.aria-label]="t('navigation.label')">
        @for (tab of tabs; track tab.id) {
          <ion-tab-button
            [tab]="tab.id"
            [href]="'/' + tab.id"
            [class.action-tab]="tab.id === 'act'"
            (click)="retap(tab.id)"
          >
            <ion-icon [name]="current === tab.id ? tab.active : tab.icon" aria-hidden="true" />
            <ion-label>{{ t('navigation.' + tab.id) }}</ion-label>
          </ion-tab-button>
        }
      </ion-tab-bar>
    </ion-tabs>
  `,
})
export class TabsPage {
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  readonly tabs = [
    { id: 'home', icon: 'home-outline', active: 'home' },
    { id: 'map', icon: 'map-outline', active: 'map' },
    { id: 'act', icon: 'add', active: 'add' },
    { id: 'ranking', icon: 'podium-outline', active: 'podium' },
    { id: 'me', icon: 'person-outline', active: 'person' },
  ];
  /** Onglet affiché ; mis à jour après chaque changement, donc encore l'ancien au moment du toucher. */
  current = '';
  constructor() {
    addIcons({ home, homeOutline, map, mapOutline, add, podium, podiumOutline, person, personOutline });
  }
  /** Toucher l'onglet déjà ouvert ramène en haut de la page, comme dans les applications natives. */
  retap(id: string): void {
    if (id !== this.current) return;
    const content = this.host.querySelector<ScrollableContent>(`app-${id} ion-content`);
    void content?.scrollToTop(380);
  }
}
