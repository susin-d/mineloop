import test from "node:test";
import assert from "node:assert/strict";
import {parse, sequence} from "./src/app/operator/commands.ts";

test("read decimals without rounding or changing units", () => {
  assert.deepEqual(parse("Lot 3 cube 2 strength eighteen point five"), {lot:3,cube:2,action:"strength",value:"18.5"});
  assert.equal(parse("Lot three cube two weight two point three four").value,"2.34");
  assert.equal(parse("தொகுதி 3 கியூப் 2 எடை இரண்டு புள்ளி மூன்று நான்கு").value,"2.34");
  assert.equal(sequence("ML-TEST-261217-03-G"),3);
});

test("only fixed commands and explicit confirmation", () => {
  for (const bad of ["don't save","save now","lot 3 released save","lot 3 cube 2 weight -1","lot 3 cube 2 strength 5.1234"]) assert.equal(parse(bad),null);
  for (const [s,a] of [["Lot 3 released","released"],["Lot 3 hold","hold"],["Bag 2 status","bag"],["Next order","next order"],["சேமி","save"],["ரத்து","cancel"]]) assert.equal(parse(s).action,a);
});
