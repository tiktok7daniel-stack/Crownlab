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
