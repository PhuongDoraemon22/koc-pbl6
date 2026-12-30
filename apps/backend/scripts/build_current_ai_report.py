"""Offline report from verified runs, including unsuccessful experiments."""
import csv,hashlib,json,math
from apps.backend.scripts.build_ai_report import ROOT,Report,percent,verify_metrics

REFERENCES=[
 ('[1] Nam Nguyen, Thang Phan, Duc-Vu Nguyen, Kiet Nguyen (2023). ViSoBERT: A Pre-Trained Language Model for Vietnamese Social Media Text Processing. EMNLP, 5191–5207. DOI:10.18653/v1/2023.emnlp-main.315.','https://aclanthology.org/2023.emnlp-main.315/'),
 ('[2] Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder, Furu Wei (2024). Multilingual E5 Text Embeddings: A Technical Report. arXiv:2402.05672.','https://arxiv.org/abs/2402.05672'),
 ('[3] Kiet Van Nguyen, Vu Duc Nguyen, Phu Xuan-Vinh Nguyen, Tham Thi-Hong Truong, Ngan Luu-Thuy Nguyen (2018). UIT-VSFC: Vietnamese Students’ Feedback Corpus for Sentiment Analysis. KSE, 19–24. DOI:10.1109/KSE.2018.8573337.','https://ieeexplore.ieee.org/document/8573337'),
 ('[4] scikit-learn 1.6. LogisticRegression.','https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LogisticRegression.html'),
 ('[5] scikit-learn 1.6. TfidfVectorizer.','https://scikit-learn.org/1.6/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html'),
 ('[6] UIT NLP. Model card ViSoBERT: cấu hình và giấy phép.','https://huggingface.co/uitnlp/visobert'),
 ('[7] intfloat. multilingual-e5-small: prefix và encoder.','https://huggingface.co/intfloat/multilingual-e5-small'),
 ('[8] UIT NLP. Bản phân phối UIT-VSFC dùng trong thí nghiệm.','https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback'),
 ('[9] Qwen Team. Qwen3-4B-Instruct-2507.','https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507'),
 ('[10] Unsloth. GGUF Q4_K_M.','https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF'),
 ('[11] ggml-org. llama.cpp b13708.','https://github.com/ggml-org/llama.cpp/releases/tag/b13708'),
 ('[12] Cục Thông tin điện tử và Chuyển đổi số. Bộ dữ liệu KOLs, MCN và Influencers; CSV công khai UTF-8, ghi ngày xuất bản 01/07/2025. Chỉ tham khảo nguồn hồ sơ, không dùng để train caption.','https://kol.gov.vn/data/kol'),
 ('[13] Mai Ngoc Ho et al. (2025). ViTIED: A Vietnamese TikTok Influencer Engagement Dataset and Big Data-Driven Predictive Framework. RIVF 2025. Dataset không dùng trong thí nghiệm 19 ngành.','https://ieeexplore.ieee.org/abstract/document/11365168'),
]

def build(evidence):
 from apps.backend.scripts.build_latest_ai_report import figures
 experiments=evidence['experiments'];models={k:v['metadata'] for k,v in experiments.items()}
 current=evidence['current_iteration'];latest=evidence['latest_iteration'];version=current['version']
 category=models[evidence['active_category_key']];sentiment=models['sentiment_gpu'];verification=current['serving_verification']
 for metadata in models.values():
  for split in ('validation','test'):verify_metrics(metadata['evaluation'][split])
 folder=ROOT/'docs/reports/ai';figures(experiments,folder,version);r=Report(folder)
 r.h('KOC.AI — AI tiếng Việt, dữ liệu 19 ngành và thực nghiệm Colab GPU',1)
 r.p(f'Cập nhật 25/12/2026. Web phục vụ ViSoBERT ngành {version} và ViSoBERT cảm xúc. Snapshot mới, model đã train và model đang phục vụ có vòng đời riêng. Số liệu đọc từ report đã đối chiếu ZIP và tính lại ma trận nhầm lẫn. Đây là pilot, chưa nghiệm thu toàn bộ SRS; mobile do thành viên khác phụ trách.')
 r.h('1. Thuật toán và mô hình đề xuất')
 r.table(['Bài toán','Phương pháp','Trạng thái'],[
  ['Phân loại 19 ngành','ViSoBERT [1,6], fine-tune toàn bộ trọng số trên T4',version+' active; phân tích nội dung và gợi ý ngành brief'],
  ['Cảm xúc','ViSoBERT fine-tune UIT-VSFC [3,8] trên T4','Active pilot; chưa có gold bình luận KOC'],
  ['Ghép KOC','Multilingual E5 cố định [2,7] + cosine từng bài có nguồn','Có truy hồi/giải thích; chưa ranker học outcome'],
  ['Đội hình chiến dịch','Tối ưu rời rạc theo phí có nguồn + heuristic đa dạng','Shortlist → hỏi giá → phương án sửa/lưu; không tự duyệt'],
  ['Viết caption/kịch bản','Qwen3-4B-Instruct-2507 [9], GGUF Q4_K_M [10], llama.cpp [11] CPU','Pretrained; dự án chưa fine-tune LLM'],
  ['Intent/risk/kiểm nội dung','Luật NLP/brand + ngành/cảm xúc + bằng chứng','Chưa có gold độc lập cho intent/fraud'],
  ['Tóm tắt hồ sơ/kết quả','Template trên dữ liệu được cấp quyền','Có nguồn; con người quyết định'],
  ['Forecast views/ER/PF','Hợp đồng dữ liệu và kiểm điều kiện','Chưa đủ outcome đúng kỳ để train/kích hoạt'],
 ])
 r.p('ViSoBERT [1] biểu diễn caption bằng XLM-RoBERTa với đầu phân loại K lớp. Dự án fine-tune cả encoder và đầu phân loại, không đề xuất kiến trúc ngôn ngữ mới. Weighted cross-entropy dùng w_c=sqrt(N/(K·n_c)), N và n_c chỉ lấy train; loss batch=−Σ_i w_yi·log p(y_i|x_i)/Σ_i w_yi. AdamW, warmup tuyến tính, gradient accumulation, FP16; checkpoint chọn bằng Macro-F1 validation.')
 r.p('E5 [2,7] giữ encoder cố định, prefix query/passage theo runtime và chuẩn hóa L2. Điểm liên quan là trung bình tối đa ba cosine cao nhất giữa brief và caption có nguồn của một KOC. Utility dùng để sắp xếp/tối ưu, không là xác suất Fit, thành công hoặc unique reach. Hồ sơ tự mô tả rõ xưởng/tổng kho/nhà xuất bản bị loại khỏi gợi ý mặc định để rà vai trò; không suy diễn quốc tịch hoặc quyền tài khoản.')
 r.p('Đội hình có giá: tối đa Σ_i u_i·x_i, x_i∈{0,1}, với Σ_i f_i·x_i≤B, số KOC trong giới hạn, tỷ trọng phí từng KOC và ngành bắt buộc. Dynamic programming lưu (số lượng, đơn vị chi phí, bitmask ngành); phí làm tròn lên, ngân sách làm tròn xuống theo bước rời rạc để tránh vượt trần. Tối ưu chỉ trên lưới chi phí này. Phương án bổ sung dùng heuristic nội dung/cơ cấu/chi phí, không được gọi là ba nghiệm tối ưu.')
 r.p('Thiếu giá vẫn có thể gợi ý shortlist/hỏi giá; tổng phí/phần dư là null nếu có giá chưa biết. Tối đa ba nhóm khác nhau, không tạo nhóm trùng để đủ số lượng. KOC nhỏ không đồng nghĩa phí thấp. Kịch bản là bản nháp sửa được; ngân sách là giới hạn nhập, không phải chi phí chốt hoặc forecast.')
 r.h('2. Dữ liệu Việt Nam và làm giàu nguồn')
 history=[]
 for item in evidence['iterations']:
  q=item['dataset']['quality'];state='Đang phục vụ' if item['active'] else 'Đã train; không phục vụ' if item['trained'] else 'Đã duyệt; chưa train'
  history.append([item['version'],q['total'],q['kocs'],f'{q["train"]} / {q["validation"]} / {q["test"]}',state])
 r.table(['Snapshot','Caption','Tài khoản','Train / validation / test','Trạng thái'],history)
 r.p('V1 lịch sử: 203 caption/179 tài khoản,143/32/28. Ngày 20/12 giữ 14 bài cho v4 và 10 cho v5. Ngày 25/12 giữ thêm 22 caption sau rà nguồn, hai lô lần lượt 12 và 10. V6 bỏ đúng một mẫu TRAIN cũ ngoài cửa sổ nguồn 365 ngày, không sửa ngày đăng hoặc holdout. 505+22−1=526 caption/357 tài khoản,466/32/28. Số bài mới không đồng nghĩa số KOC mới độc lập.')
 audit_path=ROOT/'docs/reports/ai/ai-data-enrichment-audit-20261225.json'
 if audit_path.exists():
  audit=json.loads(audit_path.read_text(encoding='utf-8'));queue=audit['expansion_review_queue'];leads=audit['discovery_leads']
  r.p(f'Audit nguồn ngày 25/12: {queue["new_vietnamese_video_ids_not_in_v6"]} video tiếng Việt mới, không trùng ID V6, đang chờ rà nhãn; {queue["suggested_labels_approved_for_training"]} mẫu được duyệt vào train. {leads["pending_review_count"]} đầu mối tìm nguồn khác chưa xác minh trang và chưa phải caption. Không cộng các mục này vào snapshot hoặc metric model. Chi tiết: docs/AI_DATA_ENRICHMENT_AUDIT_20261225.md.')
  r.table(['Ngành','Train V6','Ứng viên mới chưa duyệt'],[[label,audit['v6_dataset']['per_label'][label]['train'],queue['new_candidate_counts_by_suggested_category'].get(label,0)] for label in audit['v6_dataset']['labels']])
  r.p('KOL.gov.vn [12] có CSV công khai cho thông tin kênh, nhưng ảnh chụp ghi ngày xuất bản 2025 và không có caption. Đường dẫn tải trực tiếp không truy cập được trong phiên này; chưa nhập vào dữ liệu sản phẩm hay thí nghiệm. ViTIED [13] là nguồn nghiên cứu liên quan, không được dùng cho snapshot 19 ngành.')
 r.p('Thu thập HTML TikTok công khai thông thường, không cookie đăng nhập, vượt challenge hoặc mở lượt Apify trả phí mới. Ngày đăng và ngày đo riêng; giữ ID nguồn và hash. Preview → kiểm xung đột/tuổi nguồn → xác nhận nhập → rà nhãn → duyệt snapshot có audit. Loại nguồn bản tin/cửa hàng rõ ràng/nội dung không phù hợp/ít người theo dõi; vai trò hồ sơ công khai còn là rà soát, chưa xác minh trải nghiệm mua hàng.')
 audit=evidence['source_enrichment_20261225']['language_audit']
 r.p(f'Rà 505 mẫu nền: {audit["reviewed_samples"]} mẫu bằng chứng ngôn ngữ yếu được đọc trực tiếp, {audit["low_information_samples"]} chủ yếu hashtag ít thông tin, {audit["excluded_non_vietnamese"]} bị loại vì ngoài tiếng Việt. Có hashtag không dấu/từ mượn/thương hiệu; không dịch hoặc viết thêm caption. Một trợ lý rà theo ủy quyền, chưa gold độc lập/IAA; không xác minh quốc tịch hoặc consent riêng.')
 r.table(['Ngành','Train đang phục vụ','Validation','Test phát triển'],[[label,*[current['dataset']['summary']['splits'][s]['labels'].get(label,0) for s in ('train','validation','test')]] for label in category['labels']])
 r.h('2.1. Số liệu KOC trên web',3)
 r.p('Migration 028 nối danh mục/hồ sơ/corpus AI đến bộ đếm có nguồn: bản đo mới nhất mỗi bài, tối đa 20 bài mới nhất/90 ngày; bỏ demo, thời điểm tương lai/nguồn sai. ER công khai=trung vị 100·(likes+comments+shares)/views (ER3), khác ER4 của SRS có saves. Tổng bộ đếm chỉ cộng phần đã biết, kèm số bài có mỗi chỉ số; thiếu không tự điền 0. Khi áp dụng live,179/360 hồ sơ có ER nguồn so với trước đó ER danh mục đều trống; trang đầu có sáu điểm. Đây là phạm vi tại thời điểm kiểm, không bảo đảm mọi hồ sơ đủ dữ liệu. Phí thiếu không suy đoán từ followers.')
 r.h('3. Chia tập và đối chứng')
 r.p('Giữ nguyên 32 validation/28 test cùng creator/nội dung/nhãn từ v1 đến v6. Bổ sung chỉ train; chặn creator holdout, trùng chuẩn hóa NFC/che liên hệ, gần trùng character-4gram Jaccard≥0,85 với holdout và tối đa35 caption/creator. Không refit validation. Holdout dùng nhiều lần là benchmark phát triển, mỗi ngành1–2 test; chưa test độc lập mới hoặc temporal split FR-O04.')
 r.p('TF-IDF char_wb3–5,tối đa50.000 đặc trưng,sublinear TF [5]; LR class_weight=balanced,max_iter1000,seed42 [4], C chọn bằng validation. E5 small revision614241f622f53c4eeff9890bdc4f31cfecc418b3 giữ encoder cố định, trích đặc trưng trên T4 rồi fit LR CPU. Đây không phải fine-tune E5. Hai baseline cùng snapshot/split; ZIP chỉ xuất test của nhánh được chọn, không điền test nhánh còn thiếu.')
 r.h('4. Huấn luyện thật Google Colab T4')
 r.p(f'Model gốc {category["base_model"]}, revision {category["base_revision"]} [1,6]. Model card ghi AGPL-3.0/mục đích nghiên cứu. Colab kiểm hash/chữ ký/split và dừng nếu không CUDA. Chỉ upload mã/snapshot/chữ ký/public key có hạn một giờ; không Admin credentials/JWT/private key. Máy chủ kiểm nguồn live lại trước đăng ký/kích hoạt.')
 r.table(['Tham số','Ngành đang phục vụ','Cảm xúc'],[[key,str(category['hyperparameters'].get(key)),str(sentiment['hyperparameters'].get(key))] for key in ('seed','epochs_max','epochs_completed','learning_rate','batch_size','gradient_accumulation_steps','effective_batch_size','max_length','optimizer','weight_decay','warmup_ratio','gradient_clip_norm','mixed_precision','early_stopping_patience')])
 r.table(['Thí nghiệm GPU','GPU / Torch / CUDA','Epoch chọn / hoàn tất','Giây train'],[[key,f'{m["hardware"]["gpu_name"]} / {m["hardware"]["torch_version"]} / {m["hardware"]["cuda_version"]}',f'{m["evaluation"]["selection"]["best_epoch"]} / {m["hyperparameters"]["epochs_completed"]}',f'{m["timing"]["training_seconds"]:.2f}'] for key,m in models.items() if key=='sentiment_gpu' or key.startswith('category_visobert_')])
 r.p('UIT-VSFC [3,8] sau bỏ một mẫu trùng còn16.174 câu, giữ split11.425/1.583/3.166. Miền phản hồi sinh viên khác bình luận KOC; accuracy không thay nghiệm thu miền đích và neutral còn yếu. Writer [9–11] là pretrained CPU, chưa được dự án fine-tune GPU.')
 r.h('5. Kết quả, so sánh và quyết định phục vụ')
 r.p('Accuracy=đúng/N; Precision_c=TP/(TP+FP), Recall_c=TP/(TP+FN), F1_c=2TP/(2TP+FP+FN); Macro-F1 trung bình mọi lớp, mẫu số0 cho điểm0. Generator tính lại Accuracy/Macro-F1/support từ confusion matrix của từng ZIP/report.')
 r.table(['Thí nghiệm','Macro-F1 val','Accuracy test','Macro-F1 test'],[[key,percent(m['evaluation']['validation']['macro_f1']),percent(m['evaluation']['test']['accuracy']),percent(m['evaluation']['test']['macro_f1'])] for key,m in models.items()])
 r.table(['Baseline snapshot','TF-IDF val','Frozen E5 val','Nhánh xuất test'],[[key.rsplit('_',1)[-1],percent(m['evaluation']['selection']['comparison']['tfidf_validation_macro_f1']),percent(m['evaluation']['selection']['comparison']['e5_validation_macro_f1']),m['algorithm']] for key,m in models.items() if key!='sentiment_gpu' and not key.startswith('category_visobert_')])
 r.p(f'Đang phục vụ {version}: validation Macro-F1 {percent(category["evaluation"]["validation"]["macro_f1"])}, test Accuracy {percent(category["evaluation"]["test"]["accuracy"])}, Macro-F1 {percent(category["evaluation"]["test"]["macro_f1"])}. V4 được chọn bằng validation so v3/TF-IDF/E5 rồi kiểm CPU/nguồn trước kích hoạt. V5 thêm dữ liệu nhưng giảm điểm, không kích hoạt; mọi lần chạy được giữ, không tuyên bố dữ liệu tăng luôn làm model tốt hơn.')
 if 'category_visobert_v6' in models:
  m=models['category_visobert_v6']
  r.p(f'V6 chọn epoch {m["evaluation"]["selection"]["best_epoch"]} bằng validation Macro-F1 {percent(m["evaluation"]["validation"]["macro_f1"])}. Test Accuracy {percent(m["evaluation"]["test"]["accuracy"])}, Macro-F1 {percent(m["evaluation"]["test"]["macro_f1"])}: validation tăng nhưng test giảm. Giữ v4 phục vụ, v6 là thí nghiệm. Quyết định phát hành sau khi thấy test suy giảm là thận trọng hậu nghiệm, không là chọn model thuần validation hay phép kiểm độc lập. Cần holdout/gold mới, cross-validation theo KOC và nhiều seed trước kết luận cải thiện tổng quát.')
 cm=category['evaluation']['test']['confusion_matrix']['rows_true_columns_predicted'];n=sum(map(sum,cm));p=category['evaluation']['test']['accuracy'];z=1.959963984540054
 center=(p+z*z/(2*n))/(1+z*z/n);radius=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
 r.p(f'Model phục vụ đúng {sum(cm[i][i] for i in range(len(cm)))}/{n}; Wilson95% Accuracy {percent(center-radius)}–{percent(center+radius)}, chỉ minh họa bất định tập nhỏ, không là khoảng Macro-F1 hoặc xác suất calibrated. Chưa nhiều seed hoặc kiểm ưu thế thống kê.')
 r.figure('category_19_'+version+'_learning','Loss và Macro-F1 validation của model phục vụ; chọn epoch bằng validation.')
 r.figure('category_19_'+version+'_confusion','Ma trận ngành:28 mẫu benchmark phát triển.')
 r.table(['Ngành','Precision','Recall','F1','Support'],[[label,percent(v['precision']),percent(v['recall']),percent(v['f1-score']),v['support']] for label,v in category['evaluation']['test']['per_class'].items()])
 r.figure('sentiment_gpu_confusion','Cảm xúc UIT-VSFC; không thay benchmark KOC.')
 r.h('6. Luồng web đã kiểm thật')
 r.table(['Vai trò','Luồng'],[
  ['Marketing','Brief → ngành model gợi ý/tự xác nhận → KOC/bản đồ có nguồn → shortlist → sửa/lưu phương án → viết/sửa/kiểm/lưu nội dung → thương lượng/Actual/tóm tắt'],
  ['Quản lý Marketing','Snapshot hồ sơ → tóm tắt/rủi ro/bằng chứng → người có quyền quyết định → theo dõi/yêu cầu train'],
  ['Quản trị doanh nghiệp','Dữ liệu được cấp quyền → tóm tắt/kết quả/theo dõi trong doanh nghiệp'],
  ['Admin','Nguồn → preview/rà nhập → nhãn/snapshot → Colab T4 → hash/runtime/nguồn → đăng ký và kích hoạt riêng; queue/ngưỡng'],
 ])
 r.p('Bản đồ trước danh mục, Enter mở hồ sơ, chuyển sang followers–ER khi thiếu cặp phí–ER và ghi rõ phạm vi trang/nhóm AI. Profile có tổng bộ đếm/số bài/ngày đo. Gợi ý ngành trả phiên bản model và nút tự áp dụng, không âm thầm thay bộ lọc. Dashboard chiến dịch mở ngay AI gợi ý nhóm, xác nhận shortlist, điền/sửa/lưu kịch bản mà không chế phí.')
 r.p('Ô nhập số dùng dấu chấm hàng nghìn/dấu phẩy thập phân; FormData gửi số chuẩn theo đúng đơn vị triệu/đồng. Chọn nhanh1/5/10/20/50/100 triệu kèm tiền tương đương; giữ min/max/step,số0,reset,lỗi nghiệp vụ. Không định dạng tiền cho điện thoại/CCCD/mã thuế/tài khoản.')
 product=evidence.get('product_live_verification')
 if product:
  r.table(['Bản nháp local','Giây sinh thật','Luồng'],[[row['kind'],f'{row["generation_seconds"]:.2f}','Sinh → sửa → kiểm → xác nhận lưu; không đăng'] for row in product['checks'] if row.get('kind') in ('caption','video_script')])
  r.p('Writer: '+product['writer']['model']+', revision '+product['writer']['revision']+'. Prompt chỉ có brief được cấp quyền, không JWT/khóa/ngân sách nội bộ. Có luật đánh dấu công dụng/ưu đãi chưa có nguồn; người dùng phải rà. Hai lần đo demo không phải benchmark chất lượng/độ trễ toàn miền.')
 r.p(f'CPU serving kiểm toàn bộ {verification["samples"]} test: nhãn khớp GPU {percent(verification["prediction_agreement"])}, max probability delta {verification["maximum_probability_difference"]:.8f}. Đây là tương đương runtime, không accuracy mới. Nguồn kiểm live trước kích hoạt. Không tự đổi quyền, duyệt hoặc đăng nội dung.')
 r.h('6.1. Theo dõi vòng đời',3)
 r.p('Ledger lưu dự báo đầu tiên đủ điều kiện theo model/KOC; Actual đúng kỳ7ngày đến sau dự báo và có nguồn. Job5phút đối chiếu; không dùng khoảng nhập tay làm forecast. Offer được giữ riêng, phí thiếu null; kết quả không cộng kỳ chồng lặp. Sai lệch=(Actual−Predicted)/Predicted, cảnh báo trị tuyệt đối>9%. MAPE>10% trong3tuần hoặc coverage<70% trong4tuần hoàn chỉnh, tối thiểu5mẫu/tuần, tạo yêu cầu train có bằng chứng. Bỏ Actual0 khỏi MAPE/Predicted0 khỏi bias; thiếu/đứt tuần chưa đủ điều kiện. Không tự chạy Colab,trả phí,kích hoạt. Hai nhánh đã kiểm SQL RAM; live0dự báo hợp lệ/tuần/cảnh báo, chưa nghiệm thu shadow3/4tuần thật.')
 r.h('7. Kiểm thử và khoảng trống nghiệm thu')
 regression=evidence['software_regression']
 r.p(f'{regression["tests"]} kiểm thử backend/AI qua,{regression["failures"]}failures,{regression["errors"]}errors; một cảnh báo FastAPI/httpx deprecation. Browser Supabase thật bốn vai trò1440/390px, không overflow/lỗi JavaScript ở màn đã kiểm. V16 QA kiểm map,brief model,cùng nhóm gợi ý,entry chiến dịch,shortlist,lưu kịch bản phí null. Numeric QA kiểm định dạng/đơn vị/chọn nhanh/min/max/reset/lỗi nghiệp vụ. Số test phần mềm không là độ chính xác AI.')
 r.p('QA chỉ ghi campaign demo có nhãn loại khỏi train; không đăng,duyệt hoặc ghi số liệu KOC giả. Chờ giao diện tải xong trước ảnh nghiệm thu. Có lỗi điều khiển cell/trình chọn tệp đã xử lý, không tuyên bố mọi thao tác thành công ngay lần đầu.')
 r.table(['Còn thiếu','Bằng chứng cần'],[
  ['Forecast views/engagement/ER/PF','Feature trước dự báo,outcome đúng kỳ,temporal split/purge,baseline/calibration/coverage; chưa model active'],
  ['Ranker học outcome','Relevance/outcome gold,NDCG@5; cosine chưa thay được'],
  ['Sentiment/intent/risk miền KOC','Gold độc lập,IAA,precision/recall miền đích'],
  ['Shadow/drift thật','Có mã/job/queue; chưa đủ chuỗi forecast/Actual đúng nguồn và tuần'],
  ['Khái quát hóa19ngành','Holdout mới/nhiều seed; benchmark nhỏ đã dùng lại'],
 ])
 t=evidence['temporal_inventory']
 r.p(f'Kiểm kê lịch sử:{t["public_post_observations"]}quan sát,{t["unique_posts_observed_at_6_to_8_days"]}bài/{t["distinct_creators"]}tài khoản đo tuổi6–8ngày; chỉ{t["target_rows_with_at_least_10_prior_observed_posts"]}mục tiêu có10bài quan sát từ trước. Chưa phê duyệt forecast. Checklist232yêu cầu không phải232đã xong. Đối chiếu HTMLv16 tại docs/AI_V16_COVERAGE.md.')
 r.h('8. Minh chứng và tái lập')
 r.table(['Thí nghiệm','Run ID','SHA-256 ZIP'],[[key,v['metadata']['run_id'],v['bundle_sha256']] for key,v in experiments.items()])
 r.table(['Artifact','Giá trị'],[['Snapshot phục vụ',current['dataset']['dataset_id']],['Digest',current['dataset']['snapshot_digest']],['Snapshot mới nhất',latest['dataset']['dataset_id']],['Metadata','docs/reports/ai/experiments_19_industries.json'],['Kiểm thử',regression['junit_path']]])
 r.code('python -m apps.backend.scripts.attest_ai_dataset <approved.jsonl> --output <folder>\npython -m apps.backend.scripts.build_category_gpu_colab --folder <folder>\npython -m apps.backend.scripts.build_category_comparison --folder <folder>\n# Colab T4: train, chọn checkpoint bằng validation, tải ZIP/report/hash\npython -m apps.backend.scripts.install_transformer <model.zip> --sha256 <hash>\npython -m apps.backend.scripts.verify_transformer_serving <model.zip> <approved.jsonl> --sha256 <hash> --output <proof.json>\n# Kiểm nguồn live và quyết định phát hành riêng.\npython -m apps.backend.scripts.export_latest_ai_evidence\npython -m apps.backend.scripts.build_ai_report')
 r.p('Git giữ mã/notebook nguồn/metadata/biểu đồ/báo cáo. Corpus/weights/tài khoản/khóa riêng ngoài Git; máy khác cần artifact. Tài liệu [1–13] nêu phương pháp/nguồn gốc, điểm trong báo cáo là thực nghiệm dự án. BibTeX:docs/AI_REFERENCES.bib. Đối chiếu nguồn25/12/2026.')
 for title,url in REFERENCES:r.p(title+' '+url)
 files=r.save()
 (folder/'metrics.json').write_text(json.dumps({'content_category':category,'sentiment':sentiment},ensure_ascii=False,indent=2),encoding='utf-8')
 for filename,items in [('per_class_metrics.csv',{'content_category':category,'sentiment':sentiment}),('per_class_metrics_current.csv',models)]:
  with (folder/filename).open('w',encoding='utf-8-sig',newline='') as stream:
   writer=csv.writer(stream);writer.writerow(['experiment','split','label','precision','recall','f1','support'])
   for key,m in items.items():
    for split in ('validation','test'):
     for label,v in m['evaluation'][split]['per_class'].items():writer.writerow([key,split,label,v['precision'],v['recall'],v['f1-score'],v['support']])
 for path in folder.iterdir():
  if path.is_file() and path.suffix in ('.json','.csv','.svg'):path.write_bytes(path.read_bytes().replace(b'\r\n',b'\n'))
 hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file() and p.name!='checksums.json'}
 (folder/'checksums.json').write_bytes(json.dumps(hashes,indent=2).encode('utf-8'))
 print(json.dumps({'markdown':str(files[0]),'word':str(files[1]),'experiments_verified':len(experiments),'active_category':category['run_id'],'software_tests':regression['tests']},ensure_ascii=False))
