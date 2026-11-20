# Mentions des éléments d'interface tiers

La carte utilise [Leaflet](https://leafletjs.com) 1.9.4 (licence BSD à 2 clauses, © Volodymyr
Agafonkin et les contributeurs de Leaflet) et les fonds de carte
[OpenStreetMap](https://www.openstreetmap.org/copyright) (données sous licence ODbL, attribution
affichée sur la carte), comme le prévoit la spécification (B1).

L'application n'embarque aucune autre bibliothèque d'interface. Deux formes CSS publiées
sur [Uiverse.io](https://uiverse.io) sous licence MIT ont servi de point de départ. Elles ont été
réécrites aux couleurs de la charte (A11.1), avec des zones tactiles de 44 px et des contrastes AA.

| Élément | Source | Utilisation | Fichier |
| --- | --- | --- | --- |
| Sélecteur segmenté | Yaya12085 — <https://uiverse.io/Yaya12085/rude-mouse-79> | Choix de la langue (page « Moi ») | `src/styles/_components.scss` (`.segmented`) |
| Bouton pilule avec pastille d'icône | elijahgummer — <https://uiverse.io/elijahgummer/hard-turkey-58> | Boutons d'action (`.btn`, `.chip-icon`) | `src/styles/_components.scss` |

Le logo (`public/logo.svg`, `public/brand.svg` et l'écran de chargement) est le logo officiel fourni
par le porteur du projet, vectorisé. Les illustrations (`public/neighborhood.svg`, `public/crafts.svg`,
écrans de présentation, podium) sont créées pour le projet. Les icônes sont des Ionicons (MIT), la police est Inter (SIL OFL 1.1),
toutes deux déjà prévues par la spécification.

## Licence MIT des éléments Uiverse

Copyright (c) 2026 Yaya12085 (Yaya Mohamed)
Copyright (c) 2026 elijahgummer

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute,
sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
