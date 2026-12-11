import test from "node:test"
import assert from "node:assert/strict"
import {decodeStop,DEFAULT_STOP,validGames,stepGames,canUseStop,expectedGameLimit} from "../src/lib/play-stop.ts"
test("default and persisted selection",()=>{assert.deepEqual(decodeStop(null),DEFAULT_STOP);assert.deepEqual(decodeStop('{"mode":"limited","games":12}'),{mode:"limited",games:12})})
test("corrupt preference falls back",()=>{for(const value of ["{",'{"mode":"bad","games":10}','{"mode":"limited","games":51}','{"mode":"limited","games":1.5}'])assert.deepEqual(decodeStop(value),DEFAULT_STOP)})
test("stepper bounds",()=>{assert.equal(stepGames(1,-1),1);assert.equal(stepGames(50,1),50);assert.equal(stepGames(10,1),11);assert.equal(validGames("10"),false)})
test("missing limit cannot start; manual never changes existing cap",()=>{assert.equal(canUseStop({mode:"limited",games:null}),false);assert.throws(()=>expectedGameLimit({mode:"limited",games:null}));assert.equal(expectedGameLimit({mode:"manual",games:10}),undefined);assert.equal(expectedGameLimit({mode:"limited",games:10}),10)})
