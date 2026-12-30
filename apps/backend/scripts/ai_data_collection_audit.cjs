const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '../../..');
const queuePath = path.join(root, 'data/reports/ai-expanded-caption-review-queue.json');
const datasetPath = path.join(root, 'test-results/colab-gpu-19-v6/approved-category-19.jsonl');
const rawDir = path.join(root, 'data/raw/tiktok-public-videos');
const discoveryFiles = [
  path.join(root, 'data/reports/ai-free-expansion-v16-20261225.json'),
  path.join(root, 'data/reports/ai-free-expansion-v16-extra-20261225.json'),
];
const outputJson = path.join(root, 'docs/reports/ai/ai-data-enrichment-audit-20261225.json');
const outputMd = path.join(root, 'docs/AI_DATA_ENRICHMENT_AUDIT_20261225.md');

const readJson = (filename) => JSON.parse(fs.readFileSync(filename, 'utf8'));
const queue = readJson(queuePath);
const datasetRows = fs.readFileSync(datasetPath, 'utf8')
  .split(/\r?\n/u).filter(Boolean).map((line) => JSON.parse(line))
  .filter((row) => row.record_type === 'sample');
const rawFiles = fs.readdirSync(rawDir).filter((name) => name.toLowerCase().endsWith('.json'));
const rawRows = rawFiles.map((name) => readJson(path.join(rawDir, name)));
const discoveryRows = discoveryFiles.flatMap((filename) => readJson(filename));

function postId(value) {
  if (value == null) return '';
  const text = String(value);
  const fromUrl = text.match(/\/video\/(\d+)/u);
  return fromUrl ? fromUrl[1] : (/^\d+$/u.test(text) ? text : '');
}

const trainedPosts = new Set();
for (const row of datasetRows) {
  const id = postId(row.source?.url) || postId(row.source?.id) || postId(row.id);
  if (id) trainedPosts.add(id);
}

const byPost = new Map();
for (const item of queue) {
  const id = postId(item.post_id) || postId(item.url);
  if (!id) continue;
  const records = byPost.get(id) || [];
  records.push(item);
  byPost.set(id, records);
}

const vietnameseQueue = queue.filter((item) => item.is_vietnamese_text === true);
const uniqueVietnamese = [...byPost.values()]
  .map((records) => records.find((item) => item.is_vietnamese_text === true))
  .filter(Boolean);
const ambiguousPostIds = new Set([...byPost.entries()]
  .filter(([, records]) => new Set(records.map((item) => item.category).filter(Boolean)).size > 1)
  .map(([id]) => id));
const unambiguousVietnamese = uniqueVietnamese.filter((item) => !ambiguousPostIds.has(postId(item.post_id) || postId(item.url)));
const newVietnamese = unambiguousVietnamese.filter((item) => {
  const id = postId(item.post_id) || postId(item.url);
  return id && !trainedPosts.has(id);
});
const categories = [...new Set(datasetRows.map((row) => row.label).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'vi'));
const countBy = (rows, pick) => Object.fromEntries([...new Set(rows.map(pick).filter(Boolean))]
  .sort((a, b) => a.localeCompare(b, 'vi'))
  .map((key) => [key, rows.filter((row) => pick(row) === key).length]));

const rawPostIds = rawRows.map((row) => postId(row.row?.id)).filter(Boolean);
const rawPaidUsed = rawRows.filter((row) => row.paid_provider_used === true).length;
const rawPublic = rawRows.filter((row) => row.is_public_html === true).length;
const approvedCandidateCount = queue.filter((item) => item.training_labels_approved === true).length;
const duplicateGroups = [...byPost.values()].filter((records) => records.length > 1).length;

const splitCounts = countBy(datasetRows, (row) => row.split);
const trainCounts = countBy(datasetRows.filter((row) => row.split === 'train'), (row) => row.label);
const validationCounts = countBy(datasetRows.filter((row) => row.split === 'validation'), (row) => row.label);
const testCounts = countBy(datasetRows.filter((row) => row.split === 'test'), (row) => row.label);
const candidateCounts = countBy(newVietnamese, (row) => row.category);
const discoveryStatusCounts = countBy(discoveryRows, (row) => row.status);
const pendingDiscoveryCounts = countBy(discoveryRows.filter((row) => row.status === 'pending_review'), (row) => row.category_hint);

const report = {
  generated_at: new Date().toISOString(),
  sources: {
    v6_dataset: 'test-results/colab-gpu-19-v6/approved-category-19.jsonl',
    review_queue: 'data/reports/ai-expanded-caption-review-queue.json',
    public_snapshots: 'data/raw/tiktok-public-videos/*.json',
  },
  v6_dataset: {
    sample_count: datasetRows.length,
    labels: categories,
    split_counts: splitCounts,
    per_label: Object.fromEntries(categories.map((label) => [label, {
      train: trainCounts[label] || 0,
      validation: validationCounts[label] || 0,
      test: testCounts[label] || 0,
    }])),
  },
  public_snapshot_collection: {
    file_count: rawRows.length,
    unique_video_ids: new Set(rawPostIds).size,
    records_marked_public_html: rawPublic,
    records_marked_paid_provider: rawPaidUsed,
  },
  discovery_leads: {
    files: discoveryFiles.map((filename) => path.relative(root, filename).replaceAll(path.sep, '/')),
    rows: discoveryRows.length,
    status_counts: discoveryStatusCounts,
    pending_review_count: discoveryRows.filter((row) => row.status === 'pending_review').length,
    pending_review_category_hints: pendingDiscoveryCounts,
    paid_provider_rows: discoveryRows.filter((row) => row.paid_provider_used === true).length,
    training_label_approvals: discoveryRows.filter((row) => row.training_labels_approved === true).length,
  },
  expansion_review_queue: {
    rows: queue.length,
    vietnamese_rows: vietnameseQueue.length,
    non_vietnamese_rows: queue.length - vietnameseQueue.length,
    unique_video_ids: byPost.size,
    duplicate_video_id_groups: duplicateGroups,
    conflicting_suggested_label_duplicate_groups: ambiguousPostIds.size,
    unique_vietnamese_video_ids: uniqueVietnamese.length,
    video_ids_already_in_v6: uniqueVietnamese.filter((item) => {
      const id = postId(item.post_id) || postId(item.url);
      return trainedPosts.has(id);
    }).length,
    new_vietnamese_video_ids_not_in_v6: newVietnamese.length,
    suggested_labels_approved_for_training: approvedCandidateCount,
    new_candidate_counts_by_suggested_category: candidateCounts,
    paid_provider_rows: queue.filter((item) => item.paid_provider_used === true).length,
  },
  interpretation: [
    'Suggested categories are discovery hints; this audit does not approve any labels.',
    'Only candidates explicitly reviewed and approved through the project workflow may enter a training snapshot.',
    'The candidate count excludes exact video-id overlap with the V6 dataset, removes duplicate video ids, and excludes duplicate groups whose category hints conflict.',
    'This audit reports counts only and does not copy captions, handles, or profile data into the report.',
  ],
};

fs.writeFileSync(outputJson, `${JSON.stringify(report, null, 2)}\n`, 'utf8');

const rows = categories.map((label) => {
  const stats = report.v6_dataset.per_label[label];
  return `| ${label} | ${stats.train} | ${stats.validation} | ${stats.test} | ${candidateCounts[label] || 0} |`;
});
const markdown = `# Kiểm toán dữ liệu mở rộng tiếng Việt — 25/12/2026\n\n` +
  `Báo cáo được tạo từ snapshot V6, hàng đợi rà soát caption và tệp snapshot công khai đã lưu trong dự án. ` +
  `Script tái tạo: \`node apps/backend/scripts/ai_data_collection_audit.cjs\`.\n\n` +
  `## Kết quả rà soát nguồn\n\n` +
  `- Snapshot V6: **${datasetRows.length}** mẫu, ${categories.length} ngành; chia ${splitCounts.train || 0} train, ${splitCounts.validation || 0} validation, ${splitCounts.test || 0} test.\n` +
  `- Tệp snapshot TikTok công khai đã lưu: **${rawRows.length}**, ${new Set(rawPostIds).size} mã video duy nhất; ${rawPublic} được đánh dấu là HTML công khai, ${rawPaidUsed} ghi nhận nhà cung cấp trả phí.\n` +
  `- Hàng đợi mở rộng: **${queue.length}** dòng; ${vietnameseQueue.length} dòng được đánh dấu tiếng Việt, ${queue.length - vietnameseQueue.length} dòng không phải tiếng Việt; ${byPost.size} mã video duy nhất.\n` +
  `- Sau khi bỏ bản trùng, nhóm có gợi ý ngành xung đột và ID đã có trong V6, còn **${newVietnamese.length}** video tiếng Việt mới để rà nhãn; hiện **${approvedCandidateCount}** nhãn trong hàng đợi được duyệt cho train.\n\n` +
  `- Hai batch tìm nguồn v16 có **${discoveryRows.length}** đầu mối công khai; ${report.discovery_leads.pending_review_count} đang chờ xác minh trang nguồn, ${discoveryRows.length - report.discovery_leads.pending_review_count} không lấy được mẫu hoặc không qua kiểm tra nguồn. Đây chưa phải caption đã thu thập.\n\n` +
  `## Theo ngành\n\n` +
  `| Ngành | Train V6 | Validation V6 | Test V6 | Ứng viên tiếng Việt mới* |\n|---|---:|---:|---:|---:|\n${rows.join('\n')}\n\n` +
  `* Ứng viên mới vẫn mang trạng thái gợi ý. Chưa đưa vào huấn luyện cho tới khi được rà nhãn qua workflow của dự án.\n\n` +
  `## Giới hạn cần ghi trong báo cáo đồ án\n\n` +
  `- Nhãn trong hàng đợi là gợi ý để tìm kiếm dữ liệu, không phải nhãn chuẩn đã xác nhận. Vì vậy không cộng các ứng viên này vào quy mô train và không dùng để tuyên bố tăng độ chính xác.\n` +
  `- Bộ test V6 hiện tại nhỏ, lặp lại giữa các vòng phát triển và có rất ít mẫu mỗi ngành. Cần tập test độc lập theo KOC/thời gian sau khi duyệt thêm nhãn để kết luận về khả năng tổng quát.\n` +
  `- Báo cáo này chỉ lưu số liệu tổng hợp; không sao chép caption, handle hoặc thông tin hồ sơ vào tài liệu.\n`;
fs.writeFileSync(outputMd, markdown, 'utf8');
console.log(JSON.stringify({ outputJson, outputMd, summary: report.expansion_review_queue }, null, 2));
