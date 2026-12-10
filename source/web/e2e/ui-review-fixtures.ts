import type { Page } from "@playwright/test"

// Deterministic read-only fixture for browser screenshots. Not used by production.
const fixtureNames = ["Cannon", "Knight", "Bats", "Minion Giant", "Ice Wizard", "Fireball", "Skeletons", "Barbarian Barrel"]
const cards = fixtureNames.map((name, i) => ({
  card: name, name, file: "fixture/card.svg", cost: 3,
  variant: i === 1 ? "hero" : i === 0 || i === 2 ? "evo" : "base",
  exact: true, verified: true,
}))
const totals = { sessions: 0, with_result: 0, wins: 0, losses: 0, draws: 0, win_rate: null, crowns_for: 0, crowns_against: 0, plays: 0 }
const fixture: Record<string, unknown> = {
  info: { version: "UI review", root: "" },
  history: { rows: [], totals },
  deck_pictures: { pictures: cards, average_elixir: 3, copy_url: null },
  best_decks: { decks: [] },
  deck_choices: [],
  deck_details: null,
  builder_cards: { cards: [] },
  models: { models: [], ready: 0, provider: "offline fixture" },
  device_scan: { emulators: [], devices: [], adb: null },
  dashboard: { cards: { version: "fixture", checked_against: "fixture", playable: 0 }, decks: 0, matrix: {}, history: totals, recent: [], models_ready: 0, models: 0, evidence: {} },
  cards: { cards: [], meta: { playable: 0, version: "fixture", checked_against: "fixture" }, conflicts: [] },
  assets: { manifest: { source: "fixture", source_commit: "0000000000", licence: "test-only", count: 0, built: "fixture", missing_forms: [], cards_without_picture: [] }, verify: { pictures: 0, bad: [] } },
  knowledge: { items: [], counts: {} },
  replays: { patterns: [], cases: [], folder: "fixture" },
  session_replays: [],
}
export async function installReviewFixtures(page: Page) {
  await page.addInitScript(names => {
    if (localStorage.getItem("cf-motion") === null) localStorage.setItem("cf-motion", "reduced")
    if (localStorage.getItem("cf-theme") === null) localStorage.setItem("cf-theme", "light")
    if (localStorage.getItem("crownlab-active-deck") === null) localStorage.setItem("crownlab-active-deck", JSON.stringify({name:"Visual fixture", cards:names, playable:false}))
  }, fixtureNames)
  await page.route("**/files/fixture/card.svg", route => route.fulfill({
    contentType:"image/svg+xml",
    body:'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="120"><rect width="100" height="120" rx="8" fill="#33467a"/></svg>',
  }))
  await page.route("**/bridge", async route => {
    const req = route.request().postDataJSON()
    const exists = Object.hasOwn(fixture, req.name)
    await route.fulfill({ json: exists ? { data: fixture[req.name], app: false } : { error: "needs the app", app: false } })
  })
}
