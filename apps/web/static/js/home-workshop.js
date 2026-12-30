const workshop = document.querySelector('[data-workshop]');

if (workshop) {
  const canvas = workshop.querySelector('canvas');
  const context = canvas.getContext('2d');
  const form = workshop.querySelector('form');
  const fields = workshop.querySelector('.workshop-fields');
  const input = form.elements.campaign_line;
  const stamp = form.elements.campaign_stamp;
  const download = workshop.querySelector('[data-workshop-download]');
  const reset = workshop.querySelector('[data-workshop-reset]');
  const shuffle = workshop.querySelector('[data-workshop-shuffle]');
  const status = workshop.querySelector('[data-workshop-status]');
  const ink = '#2b2a4c';
  const defaultLine = 'Chuyện hay bắt đầu từ bạn.';
  const moods = {
    connect: {
      label: 'Gần gũi',
      number: '01',
      paper: '#b5d8c5',
      accent: '#ffe7a3',
      line: 'GẦN NHAU HƠN. KỂ CHUYỆN HAY HƠN.',
      ideas: [
        'Chuyện hay bắt đầu từ bạn.',
        'Một chút chân thành. Một kết nối mới.',
        'Chất thật, chuyện hay.',
      ],
    },
    bold: {
      label: 'Bứt phá',
      number: '02',
      paper: '#f4b6c8',
      accent: '#ffe7a3',
      line: 'KHÔNG CẦN GIỐNG AI. CHỈ CẦN ĐÚNG CHẤT.',
      ideas: [
        'Ý tưởng nhỏ. Tiếng vang lớn.',
        'Hôm nay, mình làm điều khác.',
        'Dám nghĩ mới. Dám kể khác.',
      ],
    },
    different: {
      label: 'Khác biệt',
      number: '03',
      paper: '#b7d9f2',
      accent: '#c9c3f2',
      line: 'MỘT GÓC NHÌN MỚI. MỘT CÂU CHUYỆN RIÊNG.',
      ideas: [
        'Chẳng cần theo khuôn.',
        'Một góc nhìn. Vạn điều mới.',
        'Cứ là bạn. Đã là khác biệt.',
      ],
    },
  };
  const photos = [
    { file: 'creator-style-photo.jpg', x: 0.5, y: 0.32 },
    { file: 'creator-camera-photo.jpg', x: 0.5, y: 0.36 },
    { file: 'creator-recording-photo.jpg', x: 0.42, y: 0.5 },
  ];
  let images = [];
  let mood = 'connect';
  let exportPending = false;

  function rect(x, y, width, height, fill, border = false) {
    context.fillStyle = fill;
    context.fillRect(x, y, width, height);
    if (border) {
      context.strokeStyle = ink;
      context.lineWidth = 4;
      context.strokeRect(x, y, width, height);
    }
  }

  function text(value, x, y, size, weight = 600, fill = ink, family = 'Be Vietnam Pro') {
    context.fillStyle = fill;
    context.font = `${weight} ${size}px "${family}", "Be Vietnam Pro", sans-serif`;
    context.fillText(value, x, y);
  }

  function asterisk(x, y, size, fill = ink) {
    context.save();
    context.translate(x, y);
    context.strokeStyle = fill;
    context.lineWidth = size * 0.15;
    context.lineCap = 'square';
    for (let angle = 0; angle < 3; angle += 1) {
      context.save();
      context.rotate((angle * Math.PI) / 3);
      context.beginPath();
      context.moveTo(-size / 2, 0);
      context.lineTo(size / 2, 0);
      context.stroke();
      context.restore();
    }
    context.restore();
  }

  function polaroid(index, x, y, width, angle) {
    context.save();
    context.translate(x + width / 2, y + width / 2);
    context.rotate((angle * Math.PI) / 180);
    const left = -width / 2;
    const top = -width / 2;
    rect(left + 10, top + 10, width, width * 1.18, ink);
    rect(left, top, width, width * 1.18, '#fff', true);
    const image = images[index];
    const cropSize = Math.min(image.naturalWidth, image.naturalHeight);
    context.drawImage(
      image,
      (image.naturalWidth - cropSize) * photos[index].x,
      (image.naturalHeight - cropSize) * photos[index].y,
      cropSize,
      cropSize,
      left + 12,
      top + 12,
      width - 24,
      width - 24,
    );
    asterisk(0, top + width * 1.07, 16);
    context.restore();
  }

  function splitLines(value, width) {
    const lines = [];
    let line = '';
    for (const word of value.split(/\s+/u)) {
      const candidate = line ? `${line} ${word}` : word;
      if (context.measureText(candidate).width <= width) {
        line = candidate;
        continue;
      }
      if (line) lines.push(line);
      line = '';
      // An unbroken name still needs to stay on the paper, without truncation.
      for (const character of Array.from(word)) {
        if (line && context.measureText(line + character).width > width) {
          lines.push(line);
          line = '';
        }
        line += character;
      }
    }
    if (line) lines.push(line);
    return lines;
  }

  function headline(value, width) {
    let lines;
    let size = 128;
    for (; size >= 54; size -= 2) {
      context.font = `800 ${size}px "Be Vietnam Pro", sans-serif`;
      lines = splitLines(value, width);
      if (lines.length * size * 1.14 <= 330) break;
    }
    const lineHeight = size * 1.14;
    lines.forEach((line, index) => {
      text(line, 65, 214 + index * lineHeight, size, 800, ink, 'Be Vietnam Pro');
    });
    return {
      lines,
      size,
      width,
      maxWidth: Math.max(...lines.map((line) => context.measureText(line).width)),
      bottom: 214 + (lines.length - 1) * lineHeight,
    };
  }

  function campaignStamp() {
    context.save();
    context.translate(mood === 'bold' ? 820 : 897, 912);
    context.rotate(-0.18);
    context.fillStyle = moods[mood].accent;
    context.strokeStyle = ink;
    context.lineWidth = 4;
    context.beginPath();
    context.arc(0, 0, 78, 0, Math.PI * 2);
    context.fill();
    context.stroke();
    context.beginPath();
    context.arc(0, 0, 65, 0, Math.PI * 2);
    context.stroke();
    context.textAlign = 'center';
    text('ĐÚNG', 0, -5, 26, 800);
    text('CHẤT!', 0, 30, 28, 800);
    context.restore();
  }

  function render(announce = false) {
    if (!context || images.length !== 3) return;
    const design = moods[mood];
    const value = input.value.normalize('NFC').trim().replace(/\s+/gu, ' ') || defaultLine;
    context.clearRect(0, 0, 1080, 1080);
    context.textAlign = 'left';
    rect(0, 0, 1080, 1080, design.paper);
    if (mood === 'bold') {
      rect(954, 0, 126, 1080, ink);
      context.save();
      context.translate(1037, 982);
      context.rotate(-Math.PI / 2);
      text('DÁM KHÁC.', 0, 0, 64, 800, '#ffe7a3', 'Be Vietnam Pro');
      context.restore();
      context.save();
      context.translate(1037, 437);
      context.rotate(-Math.PI / 2);
      text('ĐÚNG CHẤT.', 0, 0, 52, 800, '#f4b6c8', 'Be Vietnam Pro');
      context.restore();
    }
    if (mood === 'different') {
      rect(0, 567, 1080, 420, '#b5d8c5');
      for (let index = 0; index < 8; index += 1) {
        rect(index * 48, 567, 48, 32, index % 2 ? '#fff' : ink);
      }
    }
    text('KOC.AI', 65, 82, 37, 800, ink, 'Be Vietnam Pro');
    text('/ XƯỞNG Ý TƯỞNG', 228, 79, 19, 600);
    text(design.number, mood === 'bold' ? 861 : 961, 82, 26, 700);
    rect(65, 105, mood === 'bold' ? 830 : 950, 3, ink);
    const layout = headline(value, mood === 'bold' ? 815 : 950);

    context.save();
    context.translate(0, 511);
    context.rotate(mood === 'different' ? 0.04 : -0.035);
    rect(-30, 0, 1150, 69, design.accent, true);
    text(design.line, 65, 45, 23, 700);
    context.restore();
    if (mood === 'connect') {
      polaroid(0, 91, 639, 236, -9);
      polaroid(1, 414, 607, 236, 3);
      polaroid(2, 733, 643, 236, 9);
    } else if (mood === 'bold') {
      polaroid(2, 77, 634, 251, -12);
      polaroid(0, 366, 612, 251, 5);
      polaroid(1, 660, 663, 188, 13);
      asterisk(891, 630, 55);
    } else {
      polaroid(1, 74, 664, 209, -8);
      polaroid(2, 377, 619, 272, 3);
      polaroid(0, 784, 640, 194, 11);
      asterisk(318, 804, 57, '#7a6fe0');
    }
    if (stamp.checked) campaignStamp();
    const footerWidth = mood === 'bold' ? 830 : 950;
    rect(65, 1007, footerWidth, 2, ink);
    text('MỘT Ý TƯỞNG. NHIỀU CHẤT RIÊNG.', 65, 1047, 18, 600);
    context.textAlign = 'right';
    text('MINH HOẠ', 65 + footerWidth, 1047, 15, 500);
    context.textAlign = 'left';

    canvas.setAttribute(
      'aria-label',
      `Poster minh hoạ: ${value} Phong cách ${design.label.toLowerCase()}.${stamp.checked ? ' Có dấu ấn Đúng chất.' : ''}`,
    );
    workshop.querySelector('[data-workshop-count]').textContent = `${input.value.length} / 60`;
    workshop.querySelector('[data-workshop-edition]').textContent =
      `${design.number} / ${design.label.toLocaleUpperCase('vi')}`;
    workshop.dataset.mood = mood;
    // Expose layout metrics for browser regression checks, without duplicating the renderer.
    canvas.dataset.lineCount = String(layout.lines.length);
    canvas.dataset.textBottom = String(Math.round(layout.bottom));
    canvas.dataset.textWidth = String(Math.ceil(layout.maxWidth));
    canvas.dataset.textAreaWidth = String(layout.width);
    if (announce)
      status.textContent = `Bản nháp ${design.label.toLowerCase()}. Câu chuyện vẫn mang chất riêng của bạn.`;
  }

  form.addEventListener('submit', (event) => event.preventDefault());
  input.addEventListener('input', () => render());
  form.addEventListener('change', () => {
    mood = form.elements.campaign_mood.value;
    render(true);
  });
  shuffle.addEventListener('click', () => {
    const ideas = moods[mood].ideas;
    const current = ideas.indexOf(input.value);
    input.value = ideas[(current + 1) % ideas.length];
    render();
    status.textContent = `Một ý tưởng khác: ${input.value}`;
  });
  reset.addEventListener('click', () => {
    form.reset();
    mood = 'connect';
    render();
    status.textContent = 'Bản nháp đã trở về điểm bắt đầu.';
  });
  download.addEventListener('click', () => {
    if (exportPending) return;
    exportPending = true;
    const exportMood = mood;
    download.disabled = true;
    try {
      canvas.toBlob((blob) => {
        exportPending = false;
        download.disabled = false;
        if (!blob) {
          status.textContent = 'Chưa tải được ảnh. Bạn thử lại nhé.';
          return;
        }
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = `koc-ai-y-tuong-${exportMood}.png`;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        status.textContent = 'Ảnh đã sẵn sàng. Mang chất riêng của bạn đi xa hơn nhé.';
      }, 'image/png');
    } catch {
      exportPending = false;
      download.disabled = false;
      status.textContent = 'Trình duyệt chưa cho phép tải ảnh. Bạn thử lại nhé.';
    }
  });

  async function initialize() {
    try {
      if (!context) throw new Error('Canvas unavailable');
      images = await Promise.all(
        photos.map(async (photo) => {
          const image = new Image();
          image.src = `/static/images/${photo.file}`;
          await image.decode();
          return image;
        }),
      );
      await document.fonts.ready;
      render();
      canvas.hidden = false;
      workshop.querySelector('.workshop-fallback').hidden = true;
      fields.disabled = false;
      reset.disabled = false;
      download.disabled = false;
      workshop.dataset.state = 'ready';
    } catch {
      workshop.dataset.state = 'fallback';
      status.textContent =
        'Bản nháp minh hoạ. Xưởng sáng tạo tạm chưa sẵn sàng trên trình duyệt này.';
    }
  }
  // Prioritize the first scene and native account navigation over the offscreen canvas.
  if ('requestIdleCallback' in window) requestIdleCallback(initialize, { timeout: 1200 });
  else setTimeout(initialize, 150);
}
