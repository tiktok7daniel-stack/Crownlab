import { defineConfig, devices } from "@playwright/test"

// Isolated browser QA for a Vite production build; never starts the Windows app or game.
export default defineConfig({
  testDir: "e2e",
  testMatch: /ui-(completion|review|visual)\.spec\.ts$/,
  outputDir: "test-results/" + (process.env.UI_REVIEW_STAGE || "ui-review"),
  snapshotPathTemplate: (process.env.UI_VISUAL_ROOT || "{testDir}/ui-visual-baseline") + "/{arg}{ext}",
  timeout: 60_000,
  expect: { timeout: 12_000 },
  workers: 1,
  reporter: [["list"], ["json", { outputFile: "test-results/" + (process.env.UI_REVIEW_STAGE || "ui-review") + "-report.json" }]],
  use: {
    baseURL: "http://127.0.0.1:4173",
    ...devices["Desktop Chrome"],
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    locale: "en-US",
    timezoneId: "UTC",
    reducedMotion: "reduce",
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run preview -- --host 127.0.0.1 --port 4173 --strictPort",
    url: "http://127.0.0.1:4173/",
    reuseExistingServer: false,
    timeout: 60_000,
  },
})
