const form = document.getElementById("compare");
const result = document.getElementById("result");
const seconds = new Intl.NumberFormat("en", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

function median(values) {
  return [...values].sort((left, right) => left - right)[1];
}

function valuesFor(prefix) {
  return [1, 2, 3].map(index => form.elements.namedItem(prefix + index).valueAsNumber);
}

function time(value) {
  return seconds.format(value) + " שניות";
}

form.addEventListener("submit", event => {
  event.preventDefault();
  const left = median(valuesFor("a"));
  const right = median(valuesFor("b"));
  const gap = Math.abs(left - right);
  const winner = left < right ? "א" : "ב";
  const summary = gap < 0.005
    ? "ההפרש קטן מ־0.005 שניות."
    : "קישור " + winner + " מהיר ב־" + time(gap) + ".";
  result.textContent = "חציון א — " + time(left) + ". חציון ב — " + time(right) + ". " + summary;
  result.hidden = false;
});
