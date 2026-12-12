async function loadSubtitleEditor() {
  const editor = document.getElementById('editor');
  const form = editor.querySelector('form');
  const select = document.getElementById('segment');
  const input = document.getElementById('subtitle');
  const status = document.getElementById('editor-status');
  const response = await fetch('raw.srt');
  if (!response.ok) return;

  const timestamp = /^\d{2}:\d{2}:\d{2},\d{3} --> \d{2}:\d{2}:\d{2},\d{3}$/;
  const segments = (await response.text()).replace(/\r\n/g, '\n').trim().split(/\n\n+/).map(block => {
    const [number, time, ...lines] = block.split('\n');
    return {number, time, text: lines.join('\n')};
  });
  if (!segments.every(({number, time, text}, index) => number === String(index + 1) &&
      timestamp.test(time) && text)) return;

  select.replaceChildren(...segments.map(({time}, index) => {
    const option = document.createElement('option');
    option.value = String(index);
    option.textContent = `${index + 1} · ${time.slice(3, 12)}–${time.slice(20)}`;
    option.dir = 'ltr';
    return option;
  }));
  const showSegment = () => {
    input.value = segments[Number(select.value)].text;
    status.textContent = '';
  };
  select.addEventListener('change', showSegment);
  input.addEventListener('input', () => {
    segments[Number(select.value)].text = input.value;
    status.textContent = '';
  });
  form.addEventListener('submit', event => {
    event.preventDefault();
    const empty = segments.findIndex(segment => !segment.text.trim());
    if (empty !== -1) {
      select.value = String(empty);
      showSegment();
      input.focus();
      status.textContent = 'השלימו את הטקסט במקטע הריק לפני ההורדה.';
      return;
    }
    const contents = segments.map(({number, time, text}) => {
      const subtitle = text.split('\n').map(line => line.trim()).filter(Boolean).join('\n');
      return `${number}\n${time}\n${subtitle}`;
    }).join('\n\n');
    const url = URL.createObjectURL(new Blob([`${contents}\n`], {type: 'application/x-subrip;charset=utf-8'}));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'chazon-whisper-edited.srt';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    status.textContent = 'הקובץ הערוך הוכן להורדה.';
  });
  showSegment();
  editor.hidden = false;
}

loadSubtitleEditor().catch(() => {
  // The two original SRT downloads remain available if the editor cannot load.
});
