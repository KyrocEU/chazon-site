const controls = document.getElementById("stage-controls");
const buttons = [...controls.querySelectorAll("button")];
const stages = buttons.map((button) => document.getElementById(button.getAttribute("aria-controls")));

function showStage(active) {
  buttons.forEach((button, index) => {
    const selected = index === active;
    button.setAttribute("aria-pressed", String(selected));
    stages[index].hidden = !selected;
  });
}

buttons.forEach((button, index) => button.addEventListener("click", () => showStage(index)));
showStage(0);
controls.hidden = false;

const copy = document.getElementById("copy");
const prompt = document.getElementById("prompt");
const status = document.getElementById("copy-status");
copy.hidden = false;
copy.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(prompt.value);
    status.textContent = "הפרומפט הועתק";
  } catch {
    prompt.focus();
    prompt.select();
    status.textContent = "הפרומפט מסומן להעתקה";
  }
});
