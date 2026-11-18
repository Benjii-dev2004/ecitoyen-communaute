import { defineConfig, devices } from '@playwright/test';
// E2E_PORT permet de lancer les tests quand un autre serveur occupe déjà le port 4200.
const port = Number(process.env['E2E_PORT'] ?? 4200);
const baseURL = `http://127.0.0.1:${port}`;
export default defineConfig({
  testDir:'./e2e', fullyParallel:true, retries: process.env['CI'] ? 1 : 0,
  use:{baseURL,trace:'retain-on-failure'},
  projects:[{name:'mobile-chromium',use:{...devices['Pixel 5']}}],
  webServer:{command:`npm start -- --port ${port}`,url:baseURL,reuseExistingServer:!process.env['CI'],timeout:120000},
});
