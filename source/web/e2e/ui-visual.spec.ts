import { test, expect } from "@playwright/test"
import { installReviewFixtures } from "./ui-review-fixtures"

// Approved references must be generated from the pinned previous UI commit, never
// from the candidate automatically. Candidate differences remain visible failures.
const cases = [
  ["play","Play"], ["decks","Decks"], ["matches","Match history"],
  ["setup","Setup & settings"], ["settings","Settings"], ["device","Device"],
  ["dashboard","Home"], ["models","AI Models"], ["cards","Cards"], ["live","Live"],
] as const
for (const [route, heading] of cases) {
  for (const width of [1440, 850]) {
    test("Visual " + route + " " + width, async ({ page }, testInfo) => {
      await installReviewFixtures(page)
      await page.setViewportSize({width,height:900})
      await page.goto("/#/" + route)
      await expect(page.getByRole("heading",{name:heading,exact:true})).toBeVisible()
      if (route === "setup") {
        await page.getByRole("button",{name:/Display and root/}).click()
        await expect(page.getByRole("heading",{name:"Display and root",exact:true})).toBeVisible()
      }
      if (route === "play") await expect(page.locator(".crown-play-slot").last()).toBeVisible()
      if (route === "matches") await expect(page.getByRole("heading",{name:"No matches yet"})).toBeVisible()
      await page.evaluate(() => document.fonts.ready)
      await page.screenshot({path:testInfo.outputPath(route+"-"+width+"-actual.png"),animations:"disabled"})
      await expect(page).toHaveScreenshot(route+"-"+width+".png",{animations:"disabled",maxDiffPixelRatio:0.02})
    })
  }
}
test("Visual compact window",async({page},testInfo)=>{
  await installReviewFixtures(page)
  await page.goto("/#/play")
  await page.getByRole("button",{name:"Compact",exact:true}).click()
  await page.setViewportSize({width:420,height:540})
  await expect(page.getByRole("tab",{name:"Live",exact:true})).toBeVisible()
  await page.evaluate(()=>document.fonts.ready)
  await page.screenshot({path:testInfo.outputPath("compact-420-actual.png"),animations:"disabled"})
  await expect(page).toHaveScreenshot("compact-420.png",{animations:"disabled",maxDiffPixelRatio:0.02})
})
