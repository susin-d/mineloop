const words: Record<string, string> = {
  கற்கள்: "blocks",
  லாட்: "lot",
  தொகுதி: "lot",
  கியூப்: "cube",
  கனசதுரம்: "cube",
  வலிமை: "strength",
  எடை: "weight",
  பை: "bag",
  நிலை: "status",
  விடுவி: "released",
  நிறுத்து: "hold",
  புள்ளி: "point",
  சேமி: "save",
  ரத்து: "cancel",
  அடுத்த: "next",
  ஆர்டர்: "order",
};
const digits =
  "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(
    " ",
  );
const tamil =
  "பூஜ்ஜியம் ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது பத்து பதினொன்று பன்னிரண்டு பதின்மூன்று பதினான்கு பதினைந்து பதினாறு பதினேழு பதினெட்டு பத்தொன்பது".split(
    " ",
  );
const tens = "twenty thirty forty fifty sixty seventy eighty ninety".split(" ");
function number(raw: string) {
  const parts = raw.split(" point ");
  if (parts.length > 2) return "";
  const [a, b, c] = parts[0].split(" ");
  if (c) return "";
  const t = tens.indexOf(a);
  let whole = parts[0];
  if (t >= 0 && (!b || /^[1-9]$/.test(b)))
    whole = String(20 + t * 10 + Number(b || 0));
  if (parts.length === 2) whole += "." + parts[1].replaceAll(" ", "");
  return /^\d+(?:\.\d{1,3})?$/.test(whole) && Number(whole) > 0 ? whole : "";
}
export function parse(raw: string) {
  const s = raw
    .trim()
    .toLowerCase()
    .replace(/[?.!]+$/, "")
    .replace(/([a-z])-(?=[a-z])/g, "$1 ")
    .split(/\s+/)
    .map((w) => {
      const n = Math.max(digits.indexOf(w), tamil.indexOf(w));
      return n >= 0 ? String(n) : Object.hasOwn(words, w) ? words[w] : w;
    })
    .join(" ");
  if (["save", "cancel", "next order", "undo"].includes(s))
    return { action: s };
  const quantity = s.match(/^blocks (.+)$/);
  if (quantity && /^\d+$/.test(number(quantity[1])))
    return { action: "blocks", value: number(quantity[1]) };
  const m = s.match(/^lot (\d+) cube (\d+) (strength|weight) (.+)$/);
  if (m && +m[1] && +m[2] && number(m[4]))
    return { action: m[3], lot: +m[1], cube: +m[2], value: number(m[4]) };
  const decision = s.match(/^lot (\d+) (released|hold)$/);
  if (decision && +decision[1])
    return { action: decision[2], lot: +decision[1] };
  const bag = s.match(/^bag (\d+) status$/);
  if (bag && +bag[1]) return { action: "bag", bag: +bag[1] };
  return null;
}

export function sequence(code: string) {
  return Number(code.match(/(?:^|-)(\d+)(?:-[CG])?$/)?.[1]);
}
