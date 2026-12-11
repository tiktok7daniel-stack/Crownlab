import { test, expect } from "@playwright/test"
import { installReviewFixtures } from "./ui-review-fixtures"

test.beforeEach(async ({ page }) => { await installReviewFixtures(page) })

const pages = [
  ["play","Play"], ["decks","Decks"], ["matches","Match history"],
  ["setup","Setup & settings"], ["dashboard","Home"], ["live","Live"],
  ["models","AI Models"], ["cards","Cards"], ["device","Device"], ["settings","Settings"],
  ["history","Match History"],
] as const

for (const [route, heading] of pages) {
  test("Responsive route: " + route, async ({ page }, testInfo) => {
    const errors: string[] = []
    page.on("pageerror", e => errors.push(String(e)))
    await page.goto("/#/" + route)
    await expect(page.getByRole("heading",{name:heading, exact:true})).toBeVisible()
    for (const width of [1440, 850, 480]) {
      await page.setViewportSize({width,height:900})
      const main = page.locator("#main")
      await expect(main).toBeVisible()
      await expect.poll(() => main.evaluate(el => el.scrollWidth <= el.clientWidth + 2)).toBe(true)
      await page.screenshot({path:testInfo.outputPath(route+"-"+width+".png"),animations:"disabled"})
    }
    expect(errors).toEqual([])
  })
}

test("History filter keyboard access, empty states and offline export", async ({ page }) => {
  await page.goto("/#/matches")
  await expect(page.getByRole("heading",{name:"No matches yet"})).toBeVisible()
  const result = page.getByRole("radiogroup",{name:"Result"})
  await result.getByRole("radio",{name:"All",exact:true}).focus()
  await page.keyboard.press("ArrowRight")
  await expect(result.getByRole("radio",{name:"Wins",exact:true})).toBeChecked()
  await page.keyboard.press("End")
  await expect(result.getByRole("radio",{name:"Draws",exact:true})).toBeChecked()
  await expect(page.getByRole("button",{name:"CSV",exact:true})).toBeDisabled()
  await expect(page.getByRole("button",{name:"JSON",exact:true})).toBeDisabled()
})

test("Cards reset and device actions reflect offline status", async ({ page }) => {
  await page.goto("/#/cards")
  await page.getByRole("textbox",{name:"Search cards"}).fill("Knight")
  await page.getByRole("button",{name:"Clear filters"}).click()
  await expect(page.getByRole("textbox",{name:"Search cards"})).toHaveValue("")
  await page.goto("/#/device")
  await expect(page.getByRole("button",{name:"Choose emulator"})).toBeDisabled()
  await expect(page.getByText("Desktop device selection is unavailable in the browser preview.")).toBeVisible()
})

test("Preferences survive reload and route change", async ({ page }) => {
  await page.goto("/#/settings")
  await page.getByRole("radiogroup",{name:"Theme"}).getByRole("radio",{name:"Dark",exact:true}).click()
  await page.getByRole("radiogroup",{name:"Text size"}).getByRole("radio",{name:"Large",exact:true}).click()
  await page.getByRole("radiogroup",{name:"Deck layout"}).getByRole("radio",{name:"2 rows",exact:true}).click()
  await page.getByRole("radiogroup",{name:"Time format"}).getByRole("radio",{name:"7:30 PM",exact:true}).click()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await page.reload()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await expect(page.locator("html")).toHaveClass(/large-text/)
  await expect(page.locator("html")).toHaveAttribute("data-deck-layout","2")
  await expect(page.getByRole("radiogroup",{name:"Time format"}).getByRole("radio",{name:"7:30 PM",exact:true})).toBeChecked()
  await page.goto("/#/play")
  await expect(page.getByRole("heading",{name:"Play",exact:true})).toBeVisible()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await page.goto("/#/settings")
  await page.getByRole("button",{name:"Reset appearance",exact:true}).click()
  await expect(page.locator("html")).not.toHaveClass(/dark/)
  await expect(page.locator("html")).not.toHaveClass(/large-text/)
  await expect(page.locator("html")).toHaveAttribute("data-deck-layout","1")
})

test("Desktop-only deck mutations cannot be invoked in preview", async ({ page }) => {
  const mutations: string[] = []
  page.on("request",req=>{
    if(req.url().endsWith("/bridge") && req.method()==="POST"){
      const body=req.postDataJSON()
      if(["deck_save","deck_import","use_deck","deck_delete","deck_favorite"].includes(body.name)) mutations.push(body.name)
    }
  })
  await page.goto("/#/decks")
  await expect(page.getByRole("button",{name:"Paste Deck",exact:true})).toBeDisabled()
  await expect(page.getByRole("button",{name:"Save as preset",exact:true})).toBeDisabled()
  await expect(page.getByRole("button",{name:"Save and use",exact:true})).toBeDisabled()
  expect(mutations).toEqual([])
})

for (const [route, heading] of pages) {
  test("Dark responsive route: " + route, async ({ page }, testInfo) => {
    const errors: string[] = []
    page.on("pageerror", e => errors.push(String(e)))
    await page.goto("/#/" + route)
    await expect(page.getByRole("heading",{name:heading,exact:true})).toBeVisible()
    await page.getByRole("button",{name:"Dark theme",exact:true}).click()
    await expect(page.locator("html")).toHaveClass(/dark/)
    for (const width of [1440,850,480]) {
      await page.setViewportSize({width,height:900})
      const main=page.locator("#main")
      await expect.poll(()=>main.evaluate(el=>el.scrollWidth<=el.clientWidth+2)).toBe(true)
      await page.screenshot({path:testInfo.outputPath(route+"-dark-"+width+".png"),animations:"disabled"})
    }
    expect(errors).toEqual([])
  })
}


test("Offline gameplay lab supports manual selection, cancellation, placement and reactions", async ({page})=>{
  await page.goto("/#/live")
  await page.getByRole("button",{name:"Open offline review"}).click()
  const lab=page.getByLabel("Offline gameplay review")
  await expect(lab.getByText("No replay selected.",{exact:false})).toBeVisible()
  await lab.getByRole("button",{name:"Knight",exact:true}).click()
  await lab.getByRole("button",{name:"Cancel selection"}).click()
  await lab.getByRole("button",{name:"Tile 1",exact:true}).click()
  await expect(lab.getByText("0 simulated placements",{exact:false})).toBeVisible()
  await lab.getByRole("button",{name:"Fireball",exact:true}).click()
  await lab.getByRole("button",{name:"Tile 2",exact:true}).click()
  await expect(lab.getByRole("button",{name:"Tile 2, Fireball",exact:true})).toBeVisible()
  await lab.getByRole("button",{name:"Good game",exact:true}).click()
  await expect(lab.getByText("Good game",{exact:true}).last()).toBeVisible()
  await lab.getByRole("button",{name:"Knight",exact:true}).dragTo(lab.getByRole("button",{name:"Tile 3",exact:true}))
  await expect(lab.getByRole("button",{name:"Tile 3, Knight",exact:true})).toBeVisible()
})

test("Offline gameplay lab imports recorded scores and never invents missing scores",async({page})=>{
  await page.goto("/#/live")
  await page.getByRole("button",{name:"Open offline review"}).click()
  const lines=[
    {frame:1,outcome:"proposal",decision:{card:"Knight"},policy_review:{schema:"crownlab.policy-review/1",source:"farmer_policy_replay",play_probability:0.6,cards:[{name:"Knight",probability:0.75},{name:"Cannon",probability:0.25}]}},
    {frame:2,outcome:"neural_wait"}
  ]
  await page.getByLabel("Open recorded decision JSONL").setInputFiles({name:"synthetic-replay.jsonl",mimeType:"text/plain",buffer:Buffer.from(lines.map(row=>JSON.stringify(row)).join("\n"))})
  await expect(page.getByRole("progressbar",{name:"Knight recorded score"})).toHaveAttribute("aria-valuenow","75")
  await page.getByRole("button",{name:"Next",exact:true}).click()
  await expect(page.getByText("No per-card scores were recorded in this event.",{exact:false})).toBeVisible()
  await expect(page.getByRole("progressbar")).toHaveCount(0)
  await page.getByLabel("Open recorded decision JSONL").setInputFiles({name:"bad.jsonl",mimeType:"text/plain",buffer:Buffer.from("{invalid")})
  await expect(page.getByRole("alert")).toContainText("Invalid JSON")
})


test("Play stop settings are keyboard accessible, bounded and persisted", async ({ page }) => {
  await page.goto("/#/play")
  const section=page.getByRole("region",{name:"Session stop settings"})
  await expect(section.getByRole("button",{name:"When I stop it"})).toHaveAttribute("aria-pressed","true")
  await section.getByRole("button",{name:"After a limit"}).click()
  await expect(section.getByLabel("Game limit",{exact:true})).toHaveText("10")
  await section.getByRole("button",{name:"Increase games"}).click()
  await expect(section.getByLabel("Game limit",{exact:true})).toHaveText("11")
  await page.reload()
  await expect(section.getByRole("button",{name:"After a limit"})).toHaveAttribute("aria-pressed","true")
  await expect(section.getByLabel("Game limit",{exact:true})).toHaveText("11")
  await section.getByRole("button",{name:"Remove game limit"}).click()
  await expect(section.getByLabel("Game limit",{exact:true})).toHaveCount(0)
  await section.getByRole("button",{name:"Add a limit"}).click()
  await expect(section.getByLabel("Game limit",{exact:true})).toHaveText("10")
  await page.setViewportSize({width:480,height:900})
  await expect.poll(()=>page.locator("#main").evaluate(el=>el.scrollWidth<=el.clientWidth+2)).toBe(true)
  await section.getByRole("button",{name:"When I stop it"}).focus()
  await page.keyboard.press("Enter")
  await expect(section.getByLabel("Game limit",{exact:true})).toHaveCount(0)
  await expect(section.getByText("The existing session cap still applies",{exact:false})).toBeVisible()
})
