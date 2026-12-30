import { api, escape as e, icons, toast } from '../ui.js';
import { clayRing } from '../clay-charts.js';
import { InspirationShelf, welcomeCollage } from './inspiration.js';
import {
  mountCampaignShelves,
  releaseCampaignShelves,
} from './campaign-shelf.js';

const moods = [
  [
    'burst',
    'Bùng nổ',
    'flame',
    'Hôm nay, dành năng lượng cho một ý tưởng thật lớn.',
  ],
  [
    'gentle',
    'Nhẹ nhàng',
    'leaf',
    'Từng việc nhỏ, từng bước tiến. Cứ theo nhịp của bạn.',
  ],
  [
    'focus',
    'Tập trung',
    'headphones',
    'Chọn một việc quan trọng. Cho nó trọn sự chú ý.',
  ],
  [
    'creative',
    'Sáng tạo',
    'lightbulb',
    'Một góc nhìn khác có thể mở ra cả một câu chuyện.',
  ],
];
// Authored creative prompts, not generated recommendations or AI predictions.
const ideas = [
  'Mở đầu bằng một câu hỏi mà khách hàng của bạn vẫn ngại hỏi.',
  'Kể về một lần thử chưa thành công, rồi cho thấy bạn đã thay đổi điều gì.',
  'Đặt sản phẩm vào một ngày bình thường. Chi tiết nào khiến câu chuyện đáng nhớ?',
  'Thử kể cùng một câu chuyện bằng ba góc nhìn: người dùng, người làm, người quan sát.',
  'Biến một thông số khó nhớ thành một tình huống thật dễ hình dung.',
  'Bắt đầu từ một bình luận có thật và xây dựng nội dung trả lời nó.',
  'Bỏ lời thoại trong năm giây đầu. Chỉ để hình ảnh và âm thanh kể chuyện.',
  'Thử một nội dung hậu trường: điều gì thường không xuất hiện trong bản hoàn chỉnh?',
  'Kết bằng một câu hỏi mở để người xem kể tiếp câu chuyện của chính họ.',
  'Chọn một thói quen nhỏ và tìm ra điều thú vị mà mọi người thường bỏ qua.',
  'Một sản phẩm, hai cách sử dụng thực tế. Góc nhìn nào hợp với thông điệp của bạn?',
  'Viết một ý tưởng không dùng đến các từ quen thuộc trong ngành của bạn.',
];
const levels = [
  'Tân binh casting',
  'Thợ săn KOC',
  'Nhà kể chuyện',
  'Bậc thầy chiến dịch',
  'Huyền thoại KOC',
];
const kinds = {
  condition: ['Điều kiện', 'clipboard-check'],
  task: ['Công việc', 'list-todo'],
  risk: ['Rủi ro', 'shield-alert'],
  budget: ['Ngân sách', 'wallet'],
  approval: ['Hồ sơ đã gửi', 'send'],
  content: ['Nội dung', 'clapperboard'],
};
const actions = {
  create: 'Tạo chiến dịch',
  note_add: 'Thêm ghi chú',
  task_save: 'Cập nhật công việc',
  task_toggle: 'Cập nhật tiến độ công việc',
  milestone_save: 'Cập nhật mốc triển khai',
  milestone_toggle: 'Cập nhật mốc triển khai',
  targets: 'Cập nhật mục tiêu',
  submit: 'Gửi hồ sơ duyệt',
  budget_request: 'Gửi đề nghị ngân sách',
  condition_report: 'Báo cáo điều kiện',
  content_save: 'Lưu nội dung',
  actual_save: 'Nhập số liệu thực tế',
  fee_finalize: 'Chốt giá hợp tác',
  risk_report: 'Báo cáo xử lý rủi ro',
  budget_seen: 'Đọc phản hồi ngân sách',
};
const num = (n) =>
  new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(n);
const href = (row) =>
  `#/${row.route}${row.campaign_id ? `?campaign=${encodeURIComponent(row.campaign_id)}` : ''}`;
const icon = (name) => `<i data-lucide="${name}"></i>`;
const empty = (text) => `<p class="home-empty">${e(text)}</p>`;
const date = (value) =>
  value
    ? new Intl.DateTimeFormat('vi-VN', {
        day: '2-digit',
        month: '2-digit',
        timeZone: 'Asia/Ho_Chi_Minh',
      }).format(
        new Date(value.includes('T') ? value : `${value}T00:00:00+07:00`),
      )
    : 'Chưa đặt hạn';

export class MarketingHome {
  constructor(container) {
    this.container = container;
    this.version = 0;
    this.inspiration = new InspirationShelf(container);
    this.container.addEventListener('click', (event) => this.click(event));
    this.container.addEventListener(
      'toggle',
      (event) => {
        if (!event.target.matches('.home-fold') || !this.panelKey) return;
        this.panelState = [
          ...this.container.querySelectorAll('.home-fold'),
        ].map((fold) => fold.open);
        try {
          localStorage.setItem(this.panelKey, JSON.stringify(this.panelState));
        } catch {}
      },
      true,
    );
  }

  cancel() {
    ++this.version;
    releaseCampaignShelves(this.container);
    this.inspiration.cancel();
    this.data = null;
    this.operations = null;
  }

  render(snapshot, shelf) {
    this.cancel();
    this.snapshot = snapshot;
    this.shelf = shelf;
    this.filter = 'all';
    this.expanded = false;
    this.storageKey = `koc-studio-mood:${snapshot.profile.id}`;
    this.panelKey = `koc-studio-home-panels:${snapshot.profile.id}`;
    this.panelState = [];
    this.mood = 'creative';
    try {
      this.mood = localStorage.getItem(this.storageKey) || 'creative';
      const panels = JSON.parse(localStorage.getItem(this.panelKey) || '[]');
      if (Array.isArray(panels))
        this.panelState = panels.map((value) => value === true);
    } catch {}
    if (!moods.some(([id]) => id === this.mood)) this.mood = 'creative';
    this.idea =
      Math.abs(
        [...snapshot.today].reduce((sum, ch) => sum + ch.charCodeAt(0), 0),
      ) % ideas.length;
    this.container.innerHTML = `<div class="marketing-home home-workspace"><header class="home-heading"><div><p class="studio-eyebrow">${e(snapshot.company.name)} / STUDIO CÁ NHÂN</p><h1>Không gian của tôi</h1></div><button class="studio-icon" data-action="refresh" title="Cập nhật dữ liệu" aria-label="Cập nhật dữ liệu">${icon('refresh-cw')}</button></header>
      <section class="home-welcome home-welcome--visual" id="home-welcome" aria-label="Nhịp sáng tạo hôm nay"></section>
      <nav class="home-shortcuts" aria-label="Bắt đầu nhanh"><a class="btn" href="#/new-campaign">${icon('plus')}Tạo chiến dịch</a><a href="#/kocs/discover">${icon('scan-search')}Khám phá KOC</a><a href="#/content/calendar">${icon('calendar-days')}Lịch triển khai</a><a href="#/results/reports">${icon('chart-no-axes-combined')}Báo cáo</a></nav>
      <div id="home-business" aria-live="polite" aria-busy="true"><p class="studio-loading">${icon('loader-circle')}Đang mở sổ công việc...</p></div>
      <div class="home-creative-row">${this.inspiration.markup(snapshot.profile.id)}<section class="home-idea" id="home-idea-panel" aria-label="Ý tưởng hôm nay">${this.ideaMarkup()}</section></div></div>`;
    this.inspiration.mount();
    this.paintWelcome();
    this.load();
  }

  paintWelcome() {
    const mood = moods.find(([id]) => id === this.mood);
    const hour = Number(
      new Intl.DateTimeFormat('en-GB', {
        hour: '2-digit',
        hourCycle: 'h23',
        timeZone: 'Asia/Ho_Chi_Minh',
      }).format(new Date()),
    );
    const greeting =
      hour < 11
        ? 'Chào buổi sáng'
        : hour < 14
          ? 'Chào buổi trưa'
          : hour < 18
            ? 'Chào buổi chiều'
            : 'Chào buổi tối';
    const node = this.container.querySelector('#home-welcome');
    node.dataset.mood = this.mood;
    node.innerHTML = `<div class="home-welcome-copy"><p class="home-date">${icon('calendar-days')}<time datetime="${e(this.snapshot.today)}">${new Intl.DateTimeFormat('vi-VN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date(`${this.snapshot.today}T12:00:00+07:00`))}</time></p><h2><span class="home-greeting">${greeting},</span> <span class="home-welcome-name">${e(this.snapshot.profile.full_name)}!</span></h2><p>${mood[3]}</p><div class="home-moods" role="group" aria-label="Chọn nhịp làm việc">${moods.map(([id, title, symbol]) => `<button data-home-mood="${id}" aria-pressed="${id === this.mood}">${icon(symbol)}${title}</button>`).join('')}</div></div>${welcomeCollage()}`;
    icons();
  }

  async load() {
    const version = ++this.version;
    this.container
      .querySelector('#home-business')
      .setAttribute('aria-busy', 'true');
    const [home, operations] = await Promise.allSettled([
      api('/api/v1/studio/home'),
      api('/api/v1/operations'),
    ]);
    if (version !== this.version) return;
    if (
      [home, operations].some(
        (r) => r.status === 'rejected' && r.reason.status === 401,
      )
    ) {
      location.assign('/auth/login');
      return;
    }
    if (home.status === 'rejected') {
      const node = this.container.querySelector('#home-business');
      node.setAttribute('aria-busy', 'false');
      node.innerHTML = `<div class="form-error" role="alert">${e(home.reason.message)}</div><button class="btn o" data-home-action="retry">${icon('refresh-cw')}Thử lại</button>`;
      icons();
      return;
    }
    this.data = home.value;
    this.operations =
      operations.status === 'fulfilled' ? operations.value : null;
    this.operationsError =
      operations.status === 'rejected' ? operations.reason.message : '';
    this.paint();
  }

  ideaMarkup() {
    return `<div class="home-section-title"><h2>Ý tưởng hôm nay</h2>${icon('lightbulb')}</div><blockquote id="home-idea" aria-live="polite">${e(ideas[this.idea])}</blockquote><button class="btn o" data-home-action="idea">${icon('shuffle')}Một ý tưởng khác</button>`;
  }

  paint() {
    const d = this.data,
      m = d.metrics,
      xp = d.xp;
    const level = Math.min(4, Math.floor(xp / 60)),
      maxed = level === 4;
    const next = (level + 1) * 60,
      progress = maxed ? 100 : Math.round(((xp - level * 60) / 60) * 100);
    const nextQuest = d.quests.find((q) => q.done < q.total);
    const metrics = [
      [
        'Lượt xem',
        m.views,
        '',
        `${num(m.measured_campaigns)} chiến dịch có bản đo`,
        'eye',
      ],
      [
        'Tương tác',
        m.er,
        '%',
        m.views > 0
          ? `${num(m.engagements)} lượt tương tác`
          : 'Chưa đủ lượt xem để tính',
        'heart',
      ],
      [
        'ROAS',
        m.roas,
        'x',
        `${num(m.roas_campaigns)} bản đo có quy doanh thu và chi phí`,
        'trending-up',
      ],
      [
        'CPM',
        m.cpm,
        ' đ',
        `${num(m.cpm_campaigns)} bản đo có chi phí`,
        'coins',
      ],
    ];
    const node = this.container.querySelector('#home-business');
    const folds = [...node.querySelectorAll('.home-fold')].map(
      (fold) => fold.open,
    );
    const recent = [
      ...d.recent_campaigns.map((row) => ({
        ...this.snapshot.campaigns?.find((item) => item.id === row.id),
        ...row,
      })),
      ...(this.snapshot.campaigns || []).filter(
        (row) => row.owner_id === this.snapshot.profile.id,
      ),
    ]
      .filter(
        (row, index, items) =>
          items.findIndex((item) => item.id === row.id) === index,
      )
      .slice(0, 6);
    node.setAttribute('aria-busy', 'false');
    node.innerHTML = `<div class="home-companion-row"><section class="home-companion" aria-labelledby="home-koc-title"><span class="home-koc-mark" aria-hidden="true">${icon('smile')}</span><div><h2 id="home-koc-title">Kốc nhắn bạn</h2><p>${nextQuest ? `Còn ${num(nextQuest.total - nextQuest.done)} việc ở chặng “${e(nextQuest.title.toLowerCase())}”. Mỗi bước nhỏ đều đáng ghi nhận.` : d.counts.campaigns ? 'Các chặng hiện có đã xong. Dành một khoảng thở cho ý tưởng tiếp theo nhé.' : 'Một câu chuyện mới đang chờ bạn. Bắt đầu từ brief đầu tiên nhé.'}</p></div></section><section class="home-level" aria-labelledby="home-level-title"><div>${icon('award')}<h2 id="home-level-title">${levels[level]}</h2><strong>${num(xp)} XP</strong></div><p>${maxed ? 'Chất riêng đã thành dấu ấn.' : `${num(next - xp)} điểm nữa tới ${levels[level + 1]}`}</p><progress value="${progress}" max="100" aria-label="Tiến độ cấp độ">${progress}%</progress><details><summary>Cách tính điểm</summary><p>Tạo chiến dịch +20; đóng chiến dịch +30; ký hợp đồng +15; chốt giá +10; duyệt tuân thủ +10; hoàn thành mốc +5. Tính theo bản ghi hiện có, không phải điểm AI.</p></details></section></div>
      <section class="home-section" aria-labelledby="home-quests-title"><div class="home-section-title"><h2 id="home-quests-title">Tiến độ các chặng</h2><span>Các chiến dịch đang làm</span></div><div class="home-quests">${d.quests.map((q) => `<a href="${href(q)}" class="home-quest">${icon(q.total && q.done === q.total ? 'circle-check' : 'circle-dashed')}<span>${e(q.title)}<progress value="${q.done}" max="${Math.max(1, q.total)}" aria-label="${e(q.title)}">${num(q.done)} / ${num(q.total)}</progress></span><b>${q.total ? `${num(q.done)}/${num(q.total)}` : 'Chưa có'}</b>${icon('arrow-up-right')}</a>`).join('')}</div></section>
      <section class="home-section" aria-labelledby="home-inbox-title"><div class="home-section-title"><div><p class="studio-eyebrow">ƯU TIÊN CHO HÔM NAY</p><h2 id="home-inbox-title">Việc cần làm <span class="chip">${num(d.queue_counts.all)}</span></h2></div><span>Việc được giao và chiến dịch bạn phụ trách</span></div><div class="home-filters" role="group" aria-label="Lọc công việc">${[
        ['all', 'Tất cả'],
        ['overdue', 'Quá hạn'],
        ['soon', 'Trong 7 ngày'],
      ]
        .map(
          ([id, label]) =>
            `<button data-home-filter="${id}" aria-pressed="${id === this.filter}">${label}<b>${num(d.queue_counts[id])}</b></button>`,
        )
        .join('')}</div><div id="home-queue"></div></section>
      <section class="home-section" aria-labelledby="home-performance-title"><div class="home-section-title"><div><p class="studio-eyebrow">BẢN ĐO GẦN NHẤT CỦA TỪNG CHIẾN DỊCH</p><h2 id="home-performance-title">Dấu ấn của bạn</h2></div><a class="studio-text-button" href="#/results/overview">Xem kết quả${icon('arrow-up-right')}</a></div><div class="home-metrics">${metrics.map(([label, value, unit, sub, symbol], i) => `<article class="card home-metric home-tone-${i}"><div>${e(label)}${icon(symbol)}</div><strong>${value == null ? 'Chưa có' : num(value) + unit}</strong><small>${e(sub)}</small></article>`).join('')}</div><p class="home-metric-note">Bản đo có nguồn; không cộng dồn các lần nhập lại. Các chiến dịch có thể có kỳ đo khác nhau.</p></section>
      <div class="home-two-columns"><section class="home-section" aria-labelledby="home-chart-title"><div class="home-section-title"><h2 id="home-chart-title">Lượt xem theo chiến dịch</h2></div>${d.chart.length ? `<div class="home-chart">${d.chart.map((row) => `<a href="#/results/overview?campaign=${row.campaign_id}" class="home-chart-row"><span>${e(row.name)}</span><b>${num(row.views)}</b><div class="home-chart-track"><span style="width:${Math.max(0, (row.views / Math.max(1, ...d.chart.map((x) => x.views))) * 100)}%"></span></div><small>${date(row.measured_from)} - ${date(row.measured_to)}</small></a>`).join('')}</div>` : empty('Chưa có số liệu có nguồn. Nhập kết quả thực tế khi chiến dịch được triển khai.')}</section><section class="home-section" aria-labelledby="home-agenda-title"><div class="home-section-title"><h2 id="home-agenda-title">Sắp tới</h2><span>14 ngày tới · ${num(d.agenda_total)} mốc</span></div>${d.agenda.map((row) => `<a class="home-agenda-row" href="${href(row)}"><time datetime="${row.due_date}">${date(row.due_date)}</time><span><b>${e(row.title)}</b><small>${e(row.campaign_name)}</small></span>${icon('arrow-up-right')}</a>`).join('') || empty('Chưa có mốc sắp tới.')}<a class="studio-text-button" href="#/content/calendar">Xem lịch triển khai${icon('arrow-right')}</a></section></div>
      <section class="home-section" aria-labelledby="home-recent-title"><div class="home-section-title"><div><p class="studio-eyebrow">MỖI CHIẾN DỊCH, MỘT CÂU CHUYỆN</p><h2 id="home-recent-title">Kệ chiến dịch của tôi</h2></div><a class="studio-text-button" href="#/campaigns">Tất cả chiến dịch${icon('arrow-right')}</a></div><div class="home-counters"><span>${num(d.counts.campaigns)} chiến dịch của tôi</span><span>${num(d.counts.running)} đang chạy</span><span>${num(d.counts.waiting)} chờ duyệt</span><span>${num(d.counts.completed)} hoàn thành</span></div>${this.shelf(recent)}</section>
      <section class="home-section" id="home-alerts" aria-label="Cảnh báo chủ động"></section>
      <div class="home-two-columns"><section class="home-section" aria-labelledby="home-activity-title"><div class="home-section-title"><h2 id="home-activity-title">Gần đây bạn đã</h2></div>${d.activity.map((row) => `<div class="home-activity-row">${icon('check')}<b>${e(actions[row.action] || 'Cập nhật công việc')}</b><time>${date(row.created_at)}</time></div>`).join('') || empty('Chưa có hoạt động được ghi nhận.')}</section><section class="home-section" id="home-updates" aria-label="Cập nhật gần đây"></section></div>`;
    this.organize(node, folds.length ? folds : this.panelState);
    mountCampaignShelves(node);
    this.paintQueue();
    this.paintOperations();
    const unread = document.querySelector('#studio-unread');
    unread.textContent = d.unread_count;
    unread.hidden = !d.unread_count;
    icons();
  }

  organize(node, folds) {
    const get = (id) => node.querySelector(`[aria-labelledby="${id}"]`);
    const workday = document.createElement('div');
    workday.className = 'home-workday';
    const chart = get('home-chart-title');
    const chartGrid = chart.parentElement;
    const inbox = get('home-inbox-title'),
      agenda = get('home-agenda-title');
    inbox.classList.add('card', 'home-day-panel');
    agenda.classList.add('card', 'home-day-panel');
    workday.append(inbox, agenda);
    const progress = document.createElement('details');
    progress.className = 'home-fold home-progress-fold';
    progress.open = folds[0] || false;
    progress.innerHTML = `<summary>${icon('award')}Hành trình & nhiệm vụ<small>XP và tiến độ các chặng</small><span class="home-fold-state"><span>Mở rộng</span><span>Thu gọn</span></span>${icon('chevron-down')}</summary><div class="home-fold-body"></div>`;
    progress.lastElementChild.append(
      node.querySelector('.home-companion-row'),
      get('home-quests-title'),
    );
    const review = document.createElement('details');
    review.className = 'home-fold home-review-fold';
    review.open = folds[1] || false;
    review.innerHTML = `<summary>${icon('chart-no-axes-combined')}Hiệu quả & hoạt động<small>Số liệu có nguồn và cập nhật gần đây</small><span class="home-fold-state"><span>Mở rộng</span><span>Thu gọn</span></span>${icon('chevron-down')}</summary><div class="home-fold-body"></div>`;
    review.lastElementChild.append(
      get('home-activity-title').parentElement,
    );
    chartGrid.remove();
    const alerts = node.querySelector('#home-alerts');
    const stats = document.createElement('section');
    stats.className = 'clay-stats';
    stats.setAttribute('aria-label', 'Tổng quan chiến dịch của tôi');
    stats.innerHTML = [
      ['megaphone', 'Chiến dịch của tôi', this.data.counts.campaigns, 'Trong không gian của bạn'],
      ['heart', 'Đang triển khai', this.data.counts.running, 'Chiến dịch đang chạy'],
      ['clock-3', 'Đang chờ duyệt', this.data.counts.waiting, 'Theo dõi trong hồ sơ duyệt'],
      ['circle-check', 'Đã hoàn thành', this.data.counts.completed, 'Những dấu ấn đã tạo nên'],
    ].map(([symbol, label, value, detail]) => `<article class="clay-stat"><span class="clay-stat-icon">${icon(symbol)}</span><span>${label}</span><strong>${num(value)}</strong><small>${detail}</small></article>`).join('');
    const insights = document.createElement('div');
    insights.className = 'clay-insights';
    const distribution = document.createElement('section');
    distribution.className = 'home-section clay-distribution';
    distribution.setAttribute('aria-labelledby', 'clay-distribution-title');
    const counts = this.data.counts;
    const breakdown = [
      ['Đang triển khai', counts.running, 'var(--chart-0)'],
      ['Chờ phê duyệt', counts.waiting, 'var(--chart-1)'],
      ['Đã hoàn thành', counts.completed, 'var(--chart-3)'],
      ['Các giai đoạn khác', Math.max(0, counts.campaigns - counts.running - counts.waiting - counts.completed), 'var(--chart-2)'],
    ];
    distribution.innerHTML = `<div class="home-section-title"><h2 id="clay-distribution-title">Nhịp chiến dịch</h2><span>Các chiến dịch của tôi</span></div><div class="clay-distribution-body"><div class="clay-donut" role="img" aria-label="${num(counts.campaigns)} chiến dịch: ${breakdown.map(([label, value]) => `${num(value)} ${label.toLowerCase()}`).join(', ')}">${clayRing(breakdown.map(([label, value, color]) => ({ label, value, color })))}<span><strong>${num(counts.campaigns)}</strong><small>chiến dịch</small></span></div><ul>${breakdown.map(([label, value, color]) => `<li><span style="--legend-color:${color}"></span><span>${label}</span><b>${num(value)}</b></li>`).join('')}</ul></div>`;
    insights.append(chart, distribution);
    node.replaceChildren(
      stats,
      insights,
      get('home-performance-title'),
      workday,
      alerts,
      get('home-recent-title'),
      progress,
      review,
    );
  }

  paintQueue() {
    const { queue, today } = this.data;
    const until = new Date(`${today}T12:00:00Z`);
    until.setUTCDate(until.getUTCDate() + 7);
    const end = until.toISOString().slice(0, 10);
    const rows = queue.filter(
      (r) =>
        this.filter === 'all' ||
        (r.due_date &&
          (this.filter === 'overdue'
            ? r.due_date < today
            : r.due_date >= today && r.due_date <= end)),
    );
    this.container.querySelector('#home-queue').innerHTML =
      (this.expanded ? rows : rows.slice(0, 6))
        .map((row) => {
          const [kind, symbol] = kinds[row.kind];
          return `<a class="home-inbox-row" data-kind="${row.kind}" href="${href(row)}"><span class="home-inbox-icon">${icon(symbol)}</span><span class="home-inbox-copy"><small>${kind} · ${e(row.campaign_name)}</small><b>${e(row.title)}</b></span><span class="home-inbox-due ${row.due_date && row.due_date < today ? 'is-overdue' : ''}">${row.due_date && row.due_date < today ? 'Quá hạn · ' : ''}${row.due_date ? date(row.due_date) : row.kind === 'budget' ? 'Có phản hồi mới' : 'Chưa đặt hạn'}</span><span class="home-inbox-action">${e(row.action)}${icon('arrow-up-right')}</span></a>`;
        })
        .join('') +
        (rows.length > 6
          ? `<button class="studio-text-button" data-home-action="expand">${this.expanded ? 'Thu gọn' : `Xem thêm ${num(rows.length - 6)} việc`}${icon(this.expanded ? 'chevron-up' : 'chevron-down')}</button>`
          : '') || empty('Không có việc nào trong mục này.');
    icons();
  }

  paintOperations() {
    const target = this.container.querySelector('#home-alerts');
    const op = this.operations;
    const allowed = new Set(this.data.alert_campaign_ids);
    const alerts = op?.alerts.filter((r) => allowed.has(r.campaign_id)) || [];
    target.hidden = Boolean(op && !alerts.length && !op.dismissals.length);
    target.innerHTML = `<div class="home-section-title"><h2>Cảnh báo chủ động</h2>${op?.dismissals.length ? `<button class="studio-text-button" data-home-action="restore">${icon('eye')}Hiện lại cảnh báo đã ẩn</button>` : ''}</div>${!op ? `<p class="form-error">${e(this.operationsError)}</p><button class="btn o" data-home-action="retry">${icon('refresh-cw')}Thử lại</button>` : alerts.map((row) => `<article class="home-alert-row"><span>${icon('triangle-alert')}<b>${e(row.title)}</b><p>${e(row.body)}</p></span><div><a class="btn o s" href="#/campaign/dashboard?campaign=${row.campaign_id}">${icon('arrow-up-right')}Mở chiến dịch</a><button class="studio-icon" data-home-hide="${e(row.key)}" title="Ẩn cảnh báo một ngày" aria-label="Ẩn cảnh báo một ngày: ${e(row.title)}">${icon('eye-off')}</button></div></article>`).join('') || empty('Chưa có mốc trễ, bài sát ngày hay ngân sách bất thường.')}`;
    const notifications = op
      ? [
          ...op.notifications,
          ...op.announcements.map((r) => ({ ...r, created_at: r.active_from })),
        ]
          .sort((a, b) => b.created_at.localeCompare(a.created_at))
          .slice(0, 4)
      : [];
    this.container.querySelector('#home-updates').innerHTML =
      `<div class="home-section-title"><h2>Cập nhật gần đây</h2><a class="studio-text-button" href="#/notifications">Hộp thư${icon('arrow-right')}</a></div>${notifications.map((r) => `<a href="#/notifications" class="home-notice ${r.is_read ? 'is-read' : ''}">${icon('bell')}<span><b>${e(r.title)}</b><small>${e(r.body || '')}</small></span><time>${date(r.created_at)}</time></a>`).join('') || empty(op ? 'Chưa có cập nhật mới.' : 'Chưa tải được thông báo.')}`;
  }

  async click(event) {
    if (!event.target.closest('.marketing-home')) return;
    const mood = event.target.closest('[data-home-mood]')?.dataset.homeMood;
    if (mood) {
      this.mood = mood;
      try {
        localStorage.setItem(this.storageKey, mood);
      } catch {}
      this.paintWelcome();
      this.container.querySelector(`[data-home-mood="${mood}"]`).focus();
    }
    const filter = event.target.closest('[data-home-filter]');
    if (filter && this.data) {
      this.filter = filter.dataset.homeFilter;
      this.expanded = false;
      this.container
        .querySelectorAll('[data-home-filter]')
        .forEach((b) => b.setAttribute('aria-pressed', String(b === filter)));
      this.paintQueue();
    }
    const action =
      event.target.closest('[data-home-action]')?.dataset.homeAction;
    if (action === 'idea') {
      this.idea = (this.idea + 1) % ideas.length;
      this.container.querySelector('#home-idea').textContent = ideas[this.idea];
    }
    if (action === 'expand') {
      this.expanded = !this.expanded;
      this.paintQueue();
    }
    if (action === 'retry') this.load();
    const hide = event.target.closest('[data-home-hide]');
    if ((hide || action === 'restore') && this.operations && !this.saving) {
      const version = this.version;
      const operation = hide ? 'alerts_hide' : 'alerts_restore';
      const payload = hide ? { key: hide.dataset.homeHide } : {};
      const key = JSON.stringify([operation, payload]);
      if (this.pending?.key !== key)
        this.pending = {
          key,
          body: {
            action: operation,
            payload,
            request_id: crypto.randomUUID(),
            expected_updated_at: this.operations.version,
          },
        };
      this.saving = true;
      const control = hide || event.target.closest('[data-home-action]');
      control.disabled = true;
      try {
        await api('/api/v1/operations/commands', {
          method: 'POST',
          data: this.pending.body,
        });
        this.pending = null;
        if (version === this.version) {
          toast(
            hide ? 'Đã ẩn cảnh báo trong một ngày.' : 'Đã hiện lại cảnh báo.',
          );
          await this.load();
        }
      } catch (error) {
        toast(error.message);
        if (error.status === 409 && version === this.version) {
          this.pending = null;
          await this.load();
        }
      } finally {
        this.saving = false;
        control.disabled = false;
      }
    }
  }
}
