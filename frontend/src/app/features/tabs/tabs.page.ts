import { Component } from '@angular/core';
import { IonIcon, IonLabel, IonTabBar, IonTabButton, IonTabs } from '@ionic/angular/standalone';
import { TranslocoDirective } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import { add, homeOutline, mapOutline, personOutline, podiumOutline } from 'ionicons/icons';

/** Barre d'onglets A11.3 : Accueil · Carte · Agir (+) · Classement · Moi. */
@Component({
  selector: 'app-tabs',
  imports: [IonTabs, IonTabBar, IonTabButton, IonIcon, IonLabel, TranslocoDirective],
  template: `
    <ion-tabs *transloco="let t">
      <ion-tab-bar slot="bottom" [attr.aria-label]="t('navigation.label')">
        @for (tab of tabs; track tab.id) {
          <ion-tab-button [tab]="tab.id" [href]="'/' + tab.id" [class.action-tab]="tab.id === 'act'">
            <ion-icon [name]="tab.icon" aria-hidden="true" />
            <ion-label>{{ t('navigation.' + tab.id) }}</ion-label>
          </ion-tab-button>
        }
      </ion-tab-bar>
    </ion-tabs>
  `,
})
export class TabsPage {
  readonly tabs = [
    { id: 'home', icon: 'home-outline' },
    { id: 'map', icon: 'map-outline' },
    { id: 'act', icon: 'add' },
    { id: 'ranking', icon: 'podium-outline' },
    { id: 'me', icon: 'person-outline' },
  ];
  constructor() {
    addIcons({ homeOutline, mapOutline, add, podiumOutline, personOutline });
  }
}
