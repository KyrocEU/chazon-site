const play = document.querySelector('#play');
const time = document.querySelector('#time');
const label = document.querySelector('#time-label');

function heightAt(trajectory, seconds) {
  const next = trajectory.findIndex((sample) => sample.seconds >= seconds);
  if (next === 0) return trajectory[0].y;
  if (next < 0) return trajectory.at(-1).y;
  const before = trajectory[next - 1];
  const after = trajectory[next];
  const progress = (seconds - before.seconds) / (after.seconds - before.seconds);
  return before.y + (after.y - before.y) * progress;
}

async function setupReplay() {
  const response = await fetch(new URL('table-drop.json', import.meta.url));
  if (!response.ok) return;
  const results = await response.json();
  const duration = results.steps * results.timeStep;
  const runs = [
    ['#ball-without', results.withoutTable],
    ['#ball-with', results.withTable],
  ].map(([selector, run]) => ({
    ball: document.querySelector(selector),
    trajectory: [{seconds: 0, y: results.startY}, ...run.trajectory],
  }));

  let position = 0;
  let frame = 0;

  function setTime(seconds) {
    position = seconds;
    for (const {ball, trajectory} of runs) {
      const height = heightAt(trajectory, seconds);
      ball.setAttribute('cy', 132 - 60 * height);
    }
    time.value = seconds.toFixed(2);
    label.textContent = `${seconds.toFixed(2)} שנ׳`;
  }

  function stop() {
    cancelAnimationFrame(frame);
    frame = 0;
    play.textContent = 'נגן נפילה';
  }

  play.addEventListener('click', () => {
    if (frame) {
      stop();
      return;
    }
    const from = position >= duration ? 0 : position;
    const start = performance.now();
    play.textContent = 'השהה';
    const tick = (now) => {
      setTime(Math.min(duration, from + (now - start) / 1000));
      if (position < duration) frame = requestAnimationFrame(tick);
      else stop();
    };
    frame = requestAnimationFrame(tick);
  });

  time.addEventListener('input', () => {
    const seconds = Number(time.value);
    stop();
    setTime(seconds);
  });

  setTime(duration);
  document.querySelector('#controls').hidden = false;
}

// Keep the static end positions and written results available if the replay cannot load.
setupReplay().catch((error) => console.warn('Rapier replay could not load', error));
