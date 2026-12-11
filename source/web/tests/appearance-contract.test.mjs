import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { usePlayLanguage } from "../src/lib/play-language.ts"

test("legacy Arabic preference cannot change English labels or direction", () => {
  const language = usePlayLanguage()
  assert.equal(language.rtl,false)
  assert.equal(language.t("Settings","legacy translation"),"Settings")
  assert.equal(language.t("Play"),"Play")
  assert.equal(usePlayLanguage(),language)
})
const css = readFileSync(new URL("../src/index.css",import.meta.url),"utf8")
const blocks = [css.match(/:root\s*\{\s*--background:[\s\S]*?\n\}/)?.[0], css.match(/\n\.dark\s*\{[\s\S]*?\n\}/)?.[0]]
function luminance(hex) {
  const rgb = hex.slice(1).match(/../g).map(x=>parseInt(x,16)/255).map(v=>v<=0.04045?v/12.92:((v+0.055)/1.055)**2.4)
  return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]
}
function contrast(a,b) {const x=luminance(a),y=luminance(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)}
for(const [i,mode] of ["light","dark"].entries()) {
  test(mode+" text tokens meet WCAG AA contrast", () => {
    assert.ok(blocks[i],"theme block missing")
    const tokens=Object.fromEntries([...blocks[i].matchAll(/--([\w-]+):\s*(#[\da-fA-F]{6});/g)].map(m=>[m[1],m[2]]))
    for(const [fg,bg] of [["foreground","background"],["card-foreground","card"],["popover-foreground","popover"],["muted-foreground","muted"],["muted-foreground","card"],["primary-foreground","primary"],["secondary-foreground","secondary"],["accent-foreground","accent"],["sidebar-foreground","sidebar"],["sidebar-primary-foreground","sidebar-primary"],["sidebar-accent-foreground","sidebar-accent"],["success","card"],["warning","card"],["destructive","card"]]) {
      assert.ok(tokens[fg]&&tokens[bg],fg+"/"+bg)
      assert.ok(contrast(tokens[fg],tokens[bg])>=4.5,mode+" "+fg+"/"+bg+" "+contrast(tokens[fg],tokens[bg]).toFixed(2))
    }
  })
}
