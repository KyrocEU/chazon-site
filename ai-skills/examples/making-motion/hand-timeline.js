const control = document.querySelector('#hand-control');
const frames = document.querySelector('#hand-frames');
const slider = document.querySelector('#hand-frame');
const result = document.querySelector('#hand-result');
const before = document.querySelector('#hand-before');
const after = document.querySelector('#hand-after');
const marker = document.querySelector('#hand-marker');

const sources = ['hand-before.webp', 'hand-after.webp'];

function preload(source) {
  const image = new Image();
  image.src = source;
  return image.decode();
}

async function readMeasurements() {
  const response = await fetch('hand-measurements.json');
  if (!response.ok) throw new Error('Cannot load hand measurements');
  return response.json();
}

control.hidden = false;
let loading = false;
control.addEventListener('toggle', async () => {
  if (!control.open || loading || !slider.disabled) return;
  loading = true;
  result.textContent = 'טוען את הפריימים…';
  try {
    const [measurements] = await Promise.all([readMeasurements(), ...sources.map(preload)]);
    const priorHits = new Set(measurements.before);
    const correctedHits = new Set(measurements.after);
    const status = (hits, frame) => hits.has(frame) ? 'יש חפיפה של היד' : 'אין חפיפה של היד';

    const showFrame = () => {
      const frame = slider.valueAsNumber;
      const tile = frame - Number(slider.min);
      frames.style.setProperty('--frame-x', `${(tile % 5) * 25}%`);
      frames.style.setProperty('--frame-y', `${Math.floor(tile / 5) * 25}%`);
      const position = measurements.markers[frame];
      marker.hidden = !position;
      if (position) {
        marker.style.left = `${position.x * 100}%`;
        marker.style.top = `${position.y * 100}%`;
      }
      const prior = `לפני התיקון, ${status(priorHits, frame)}`;
      const corrected = `אחרי התיקון, ${status(correctedHits, frame)}`;
      before.setAttribute('aria-label', `פריים ${frame}, ${prior}`);
      after.setAttribute('aria-label', `פריים ${frame}, ${corrected}`);
      result.textContent = `פריים ${frame} · ${prior}. ${corrected}.`;
    };

    before.style.setProperty('--frames', `url('${sources[0]}')`);
    after.style.setProperty('--frames', `url('${sources[1]}')`);
    slider.disabled = false;
    slider.addEventListener('input', showFrame);
    showFrame();
    frames.toggleAttribute('data-timeline-ready', true);
  } catch {
    result.textContent = 'הפריימים לא נטענו. אפשר לראות את פריים 38 בתמונות שמעל.';
  } finally {
    loading = false;
  }
});
