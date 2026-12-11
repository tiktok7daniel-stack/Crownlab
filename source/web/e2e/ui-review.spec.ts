import { test, expect } from "@playwright/test"
import { installReviewFixtures } from "./ui-review-fixtures"

test.beforeEach(async ({ page }) => { await installReviewFixtures(page) })

const pages = [
  ["play","Play"], ["decks","Decks"], ["matches","Match history"],
  ["setup","Setup"], ["dashboard","Home"], ["live","Live"],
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

// Browser layout coverage only: native Windows/Qt compositing needs a separate live test.
test("Window shell fills the viewport during repeated grow and shrink", async ({ page }) => {
  await page.goto("/#/setup")
  await expect(page.getByRole("heading", { name: "Setup", exact: true, level: 1 })).toBeVisible()
  for (const dark of [false, true]) {
    const themeButton = page.getByRole("button", { name: dark ? "Dark theme" : "Light theme", exact: true })
    if (await themeButton.isVisible()) await themeButton.click()
    for (const [width, height] of [[1440,900],[850,600],[480,420],[1024,720],[1920,1080],[768,480],[767,480],[1440,900]]) {
      await page.setViewportSize({ width, height })
      await expect.poll(() => page.locator(".crown-window-shell").evaluate(shell => {
        const rect = shell.getBoundingClientRect()
        const main = shell.querySelector("#main")?.getBoundingClientRect()
        const sidebar = shell.querySelector('[data-slot="sidebar-container"]')
        const rail = sidebar && getComputedStyle(sidebar).display !== "none" ? sidebar.getBoundingClientRect() : null
        const title = shell.querySelector('[data-testid="titlebar"]')?.getBoundingClientRect()
        const near = (a: number, b: number) => Math.abs(a-b) <= 1
        return near(rect.left,0) && near(rect.top,0) &&
          near(rect.width,window.innerWidth) && near(rect.height,window.innerHeight) &&
          !!main && near(main.bottom,rect.bottom) &&
          (!rail || (!!title && near(rail.top,title.bottom) && near(rail.bottom,rect.bottom))) &&
          document.documentElement.scrollWidth <= window.innerWidth + 1
      })).toBe(true)
    }
  }
})

test("English-only appearance and native color scheme remain consistent across reloads", async ({ page }) => {
  await page.goto("/#/settings")
  await expect(page.getByRole("heading",{name:"Settings",exact:true})).toBeVisible()
  await expect(page.locator("html")).toHaveAttribute("lang","en")
  await expect(page.locator("html")).toHaveAttribute("dir","ltr")
  await expect(page.locator("#play-language")).toHaveCount(0)
  const theme = page.getByRole("radiogroup",{name:"Theme",exact:true})
  for (const [label,scheme] of [["Dark","dark"],["Light","light"]]) {
    await theme.getByRole("radio",{name:label,exact:true}).click()
    await expect.poll(()=>page.locator("html").evaluate(el=>getComputedStyle(el).colorScheme)).toBe(scheme)
    await page.reload()
    await expect(theme.getByRole("radio",{name:label,exact:true})).toBeChecked()
    await expect.poll(()=>page.locator("html").evaluate(el=>getComputedStyle(el).colorScheme)).toBe(scheme)
    await expect(page.locator("html")).toHaveAttribute("lang","en")
  }
})

test("Page motion runs once on navigation, respects reduced motion and stays idle", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("cf-motion","full"))
  await page.goto("/#/settings")
  const surface=page.locator('[data-page-motion="settings"]')
  await expect(surface).toBeVisible()
  await expect(surface).toHaveCSS("animation-name","crown-page-arrive")
  await expect.poll(()=>surface.evaluate(el=>el.getAnimations().filter(a=>a.playState==="running").length)).toBe(0)
  await page.getByRole("radiogroup",{name:"Motion",exact:true}).getByRole("radio",{name:"Reduced",exact:true}).click()
  await expect(page.locator("html")).toHaveAttribute("data-motion","reduced")
  await expect(surface).toHaveCSS("animation-name","none")
  await page.evaluate(()=>{window.location.hash="/setup"})
  const setup=page.locator('[data-page-motion="setup"]')
  await expect(setup).toBeVisible()
  await expect(setup).toHaveCSS("animation-name","none")
  await expect(setup.getByRole("heading",{name:"Setup",exact:true,level:1})).toBeVisible()
})
