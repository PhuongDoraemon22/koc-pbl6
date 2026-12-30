"""Build the current Vietnamese Word/Markdown report from verified metadata."""
import csv,hashlib,json,math
from pathlib import Path

from apps.backend.scripts.build_ai_report import ROOT,Report,percent,verify_metrics


def figures(experiments,folder,version=None):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'svg.fonttype':'none'})
    def save(fig,name):
        fig.savefig(folder/(name+'.png'),dpi=300,bbox_inches='tight')
        path=folder/(name+'.svg');fig.savefig(path,bbox_inches='tight')
        path.write_text('\n'.join(line.rstrip() for line in path.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8')
        plt.close(fig)
    version=version or ('v3' if 'category_visobert_v3' in experiments else 'v2')
    for key,title,name in [('category_visobert_'+version,'ViSoBERT 19 ngành '+version,'category_19_'+version+'_confusion'),('sentiment_gpu','ViSoBERT cảm xúc UIT-VSFC','sentiment_gpu_confusion')]:
        meta=experiments[key]['metadata'];cm=meta['evaluation']['test']['confusion_matrix']
        values=np.asarray(cm['rows_true_columns_predicted']);labels=cm['labels'];n=len(labels)
        fig,ax=plt.subplots(figsize=(12,10) if n>3 else (6,5))
        normalized=values/np.maximum(values.sum(1,keepdims=True),1)
        ax.imshow(normalized,cmap='Blues',vmin=0,vmax=1)
        ax.set_xticks(range(n),labels,rotation=65 if n>3 else 20,ha='right')
        ax.set_yticks(range(n),[f'{label} (n={sum(row)})' for label,row in zip(labels,values)])
        for i in range(n):
            for j in range(n):ax.text(j,i,str(values[i,j]),ha='center',va='center',fontsize=8,color='white' if normalized[i,j]>.55 else 'black')
        ax.set(title=title+' — ma trận nhầm lẫn',xlabel='Dự đoán',ylabel='Nhãn đã gán');fig.tight_layout();save(fig,name)
    gpu=experiments['category_visobert_'+version]['metadata'];history=gpu['evaluation']['history']
    fig,axes=plt.subplots(1,2,figsize=(10,4))
    epochs=[r['epoch'] for r in history]
    axes[0].plot(epochs,[r['train_loss'] for r in history],marker='o');axes[0].set(xlabel='Epoch',ylabel='Loss train',title='ViSoBERT '+version+' — loss train')
    axes[1].plot(epochs,[r['validation']['macro_f1']*100 for r in history],marker='o')
    axes[1].axvline(gpu['evaluation']['selection']['best_epoch'],color='#b76344',linestyle='--',label='Checkpoint được chọn')
    axes[1].set(xlabel='Epoch',ylabel='Macro-F1 validation (%)',title='Chọn checkpoint bằng validation');axes[1].legend();fig.tight_layout();save(fig,'category_19_'+version+'_learning')


def main():
    evidence=json.loads((ROOT/'docs/reports/ai/experiments_19_industries.json').read_text(encoding='utf-8'))
    if evidence.get('current_iteration'):
        from apps.backend.scripts.build_current_ai_report import build
        return build(evidence)
    experiments=evidence['experiments'];models={key:value['metadata'] for key,value in experiments.items()}
    for metadata in models.values():
        for split in ('validation','test'):verify_metrics(metadata['evaluation'][split])
    category=models['category_visobert_v2'];sentiment=models['sentiment_gpu'];baseline=models['category_tfidf_v2']
    folder=ROOT/'docs/reports/ai';figures(experiments,folder)
    report=Report(folder)
    report.h('KOC.AI — Mô hình AI, dữ liệu 19 ngành và thực nghiệm Colab GPU',1)
    report.p('Cập nhật ngày 16/12/2026. Báo cáo dùng metadata được đối chiếu với ZIP tải từ Colab, kiểm tra lại ma trận nhầm lẫn và giữ nguồn dữ liệu. ViSoBERT 19 ngành v2 và ViSoBERT cảm xúc đang được triển khai ở mức pilot. Mobile do thành viên khác thực hiện. Không tuyên bố đã nghiệm thu toàn bộ SRS.')
    report.h('1. Các thành phần AI thực tế')
    report.table(['Chức năng','Phương pháp','Trạng thái thực nghiệm'],[
        ['Phân loại caption 19 ngành','Fine-tune toàn bộ uitnlp/visobert trên T4','Có train; v2 active pilot'],
        ['Cảm xúc tiếng Việt','Fine-tune toàn bộ uitnlp/visobert trên T4','Có train trên UIT-VSFC; chưa đạt nghiệm thu miền KOC'],
        ['Ghép brief với KOC / bộ nhớ chiến dịch','E5 multilingual cố định + cosine trên từng bài','Truy hồi có nguồn; chưa train ranker bằng outcome'],
        ['Gợi ý bộ lọc từ brief','Luật tiếng Việt, ngành/nền tảng và số tiền có phạm vi','Cho sửa trước khi tìm; không tự biến ngân sách thành giá KOC'],
        ['Ý định / dấu hiệu mua sắm','Luật nhận diện hỏi mua, quan tâm, tự kể đã mua, phủ định','Có ví dụ nguồn; chưa có model intent được đánh giá độc lập'],
        ['Rủi ro nội dung','Luật từ cấm/claim và bình luận lặp trên mẫu đủ lớn','Gợi ý để người phụ trách xem lại; chưa đo precision bằng gold độc lập'],
        ['Kiểm tra bản nháp','Luật thương hiệu + model ngành/cảm xúc + E5','Đưa lý do; người duyệt quyết định'],
        ['Tối ưu đội hình','Quy hoạch động 0/1 với phí có nguồn và ràng buộc','Có thuật toán tối ưu; không phải dự báo doanh thu'],
        ['Tóm tắt kết quả chiến dịch','Template có kiểm soát và trích bản đo có nguồn','Không bịa số; không cộng kỳ đo chồng lặp; chưa dùng LLM'],
        ['Dự báo hiệu quả / PF','Pipeline ER có kiểm tra dữ liệu theo thời gian','Chưa có forecast được train và nghiệm thu; thiếu feature/outcome đúng kỳ'],
    ])
    report.h('2. Thu thập và làm giàu dữ liệu Việt Nam')
    report.p('Nguồn bổ sung là metadata công khai trên trang TikTok, phát hiện URL qua chỉ mục công khai; chỉ mục không được dùng để tự gán nhãn hoặc xác nhận quốc tịch. Không dùng thêm lượt Apify trả phí. Dữ liệu đã tải từ trước được rà lại và nhập theo quy trình Admin. Trang Admin bổ sung cách dán một link công khai, xem trước rồi xác nhận nhập, lưu provider và thời điểm quan sát thực tế.')
    report.p('Mỗi nguồn giữ ID nền tảng, URL bài, ngày đăng, ngày đo và hash HTML/JSON. Giá trị thiếu giữ trống. Quan sát mới không ghi đè tệp nguồn cũ đã dùng để duyệt snapshot. Không lấy trang riêng tư, không chuyển tiếp phiên đăng nhập sang nhà cung cấp thu thập. Dữ liệu thô được loại khỏi train cho tới khi snapshot và nhãn được duyệt.')
    selection=evidence['selection'];quality=evidence['dataset']['quality'];splits=evidence['dataset']['summary']['splits']
    report.p(f'Bộ v1 có 203 caption/179 tài khoản. Bộ v2 xét {selection["candidate_rows"]} bản ghi nguồn và giữ {selection["retained_rows"]} caption thuộc {selection["creators"]} tài khoản: loại 18 caption trùng chuẩn hóa và 49 bản ghi vượt giới hạn 35 caption/tài khoản. Toàn bộ 19 ngành có ở cả ba tập; số KOC khác nhau được giữ tách giữa các tập.')
    report.table(['Tập','Caption','Tài khoản','Số ngành'],[[name,splits[key]['samples'],splits[key]['kocs'],len(splits[key]['labels'])] for key,name in [('train','Train'),('validation','Validation'),('test','Test phát triển')]])
    report.table(['Ngành','Train','Validation','Test'],[[label,*[splits[s]['labels'].get(label,0) for s in ('train','validation','test')]] for label in category['labels']])
    report.p('Nhãn do một trợ lý rà soát theo ủy quyền, chưa có gold độc lập hoặc inter-annotator agreement. Tiêu chí hướng tới nội dung tiếng Việt và tài khoản công khai phù hợp phạm vi vận hành; không xác minh quốc tịch, giao dịch thực hay sự đồng ý của từng KOC. Chín bài vừa nhập ở lô ngành ít mẫu được giữ cho đợt dataset tiếp theo và chưa nằm trong 469 mẫu đã train.')
    report.h('3. Tách dữ liệu và giới hạn đánh giá')
    report.p('Giữ đúng 32 caption validation và 28 caption test cùng các tài khoản của v1 khi mở rộng v2. Chỉ bổ sung train; chặn tài khoản thuộc holdout, loại trùng chuẩn hóa và kiểm tra gần trùng ký tự với holdout. Không đổi split theo dự đoán hoặc kết quả model. Vì các tập này đã dùng qua nhiều thí nghiệm, kết quả hiện là benchmark phát triển; cần tập độc lập mới trước kết luận tổng quát hóa cuối cùng.')
    report.p('Mỗi ngành chỉ có 1–2 mẫu test. Không suy diễn chất lượng đồng đều 19 ngành từ Accuracy chung. Chênh lệch validation giữa ViSoBERT và TF-IDF v2 chỉ khoảng 0,70 điểm phần trăm, chưa đủ bằng chứng thống kê để tuyên bố model Transformer luôn tốt hơn.')
    report.h('4. Model và cách train trên Google Colab')
    report.p('Model gốc ViSoBERT là uitnlp/visobert, revision 80164d176be1df83c1c6ded102ae222efa10d6fb, kiến trúc XLM-RoBERTa với đầu phân loại đa lớp. Đây là fine-tune toàn bộ trọng số, không phải chỉ tải pretrained model. Model card giới hạn nghiên cứu và ghi AGPL-3.0. Đây không phải PhoBERT.')
    report.table(['Tham số','19 ngành v2','Cảm xúc'],[[key,str(category['hyperparameters'].get(key)),str(sentiment['hyperparameters'].get(key))] for key in ('seed','epochs_max','epochs_completed','learning_rate','batch_size','gradient_accumulation_steps','effective_batch_size','max_length','optimizer','weight_decay','warmup_ratio','gradient_clip_norm')])
    report.p(f'Cả hai lượt chạy trên {category["hardware"]["gpu_name"]}; Torch {category["hardware"]["torch_version"]}, CUDA {category["hardware"]["cuda_version"]}, mixed precision FP16. Chọn checkpoint bằng Macro-F1 validation, không refit validation. Bộ ngành chọn epoch {category["evaluation"]["selection"]["best_epoch"]}, train {category["timing"]["training_seconds"]:.2f} giây, toàn lượt {category["timing"]["total_seconds"]:.2f} giây. Các thời gian này không gồm thao tác tay tải lên/tải xuống.')
    report.p('Cảm xúc dùng UIT-VSFC sau bỏ một câu trùng: 16.174 câu, split tác giả 11.425/1.583/3.166. Đây là phản hồi sinh viên, khác miền bình luận mua sắm KOC. Phải đánh giá riêng trên bình luận KOC có nhãn độc lập trước nghiệm thu yêu cầu chất lượng của miền đích.')
    report.p('Baseline TF-IDF dùng char_wb n-gram 3–5, tối đa 50.000 đặc trưng, sublinear TF; Logistic Regression class_weight=balanced, max_iter=1000, seed 42. Thử C=0,5/1/2/4, chọn C=2 trên validation. Baseline này fit trên CPU trong Colab. So sánh E5 dùng intfloat/multilingual-e5-small revision 614241f622f53c4eeff9890bdc4f31cfecc418b3, trích embedding bằng CUDA trên T4, giữ encoder cố định và fit đầu Logistic Regression bằng CPU; không gọi đó là fine-tune E5.')
    report.h('5. Kết quả thật và chọn model')
    report.table(['Thí nghiệm','Macro-F1 val','Accuracy test','Macro-F1 test'],[[name,percent(models[key]['evaluation']['validation']['macro_f1']),percent(models[key]['evaluation']['test']['accuracy']),percent(models[key]['evaluation']['test']['macro_f1'])] for key,name in [('category_visobert_v1','ViSoBERT 19 ngành v1'),('category_e5_v1','E5 + LR 19 ngành v1'),('category_tfidf_v2','TF-IDF + LR 19 ngành v2'),('category_visobert_v2','ViSoBERT 19 ngành v2'),('sentiment_gpu','ViSoBERT cảm xúc UIT-VSFC')]])
    report.p(f'E5 v2 đạt Macro-F1 validation {percent(baseline["evaluation"]["selection"]["comparison"]["e5_validation_macro_f1"])}. Bundle so sánh chọn TF-IDF trước E5 theo validation, nên không có bộ chỉ số test E5 v2 riêng trong bundle; không tự bổ sung một giá trị test chưa đo.')
    report.p('Quy tắc đã dùng là chọn theo Macro-F1 validation. ViSoBERT v2 đạt 75,09%, TF-IDF v2 đạt 74,39%, E5 v2 đạt 70,88%; vì vậy ViSoBERT v2 được triển khai. TF-IDF v2 có test cao hơn ở lần này; bảng giữ nguyên kết quả này, không dùng test để đổi model đã chọn hoặc tuyên bố Transformer vượt mọi baseline.')
    matrix=category['evaluation']['test']['confusion_matrix']['rows_true_columns_predicted'];n=sum(map(sum,matrix));p=category['evaluation']['test']['accuracy'];z=1.959963984540054
    center=(p+z*z/(2*n))/(1+z*z/n);radius=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    report.p(f'Accuracy ngành v2 đúng {sum(matrix[i][i] for i in range(len(matrix)))}/{n} mẫu. Khoảng Wilson 95% cho Accuracy là {percent(center-radius)}–{percent(center+radius)}; khoảng này minh họa cỡ mẫu nhỏ, không phải xác suất model đã hiệu chỉnh hoặc khoảng tin cậy cho Macro-F1.')
    report.figure('category_19_v2_learning','Loss train và Macro-F1 validation qua các epoch; đường đứt chỉ checkpoint được chọn.')
    report.figure('category_19_v2_confusion','Ma trận nhầm lẫn của ViSoBERT 19 ngành v2 trên 28 mẫu test phát triển.')
    report.table(['Ngành','Precision','Recall','F1','Support'],[[label,percent(row['precision']),percent(row['recall']),percent(row['f1-score']),row['support']] for label,row in category['evaluation']['test']['per_class'].items()])
    report.figure('sentiment_gpu_confusion','Ma trận nhầm lẫn cảm xúc trên UIT-VSFC, không phải bình luận KOC.')
    report.table(['Cảm xúc','Precision','Recall','F1','Support'],[[label,percent(row['precision']),percent(row['recall']),percent(row['f1-score']),row['support']] for label,row in sentiment['evaluation']['test']['per_class'].items()])
    report.h('6. Từ Colab tới web và truy vết')
    verification=evidence['serving_verification'];deployment=evidence['deployment']
    report.p(f'Checkpoint v2 khớp SHA-256 ZIP tải về và từng file safetensors/tokenizer. Toàn bộ {verification["samples"]} mẫu test được suy luận lại trên CPU máy chủ: {percent(verification["prediction_agreement"])} nhãn khớp GPU, chênh xác suất tối đa {verification["maximum_probability_difference"]:.8f}. Đây là kiểm tra tương đương runtime, không phải benchmark accuracy mới. Model active: {category["run_id"]}; Admin xác minh snapshot Supabase còn ready trước khi kích hoạt pilot.')
    report.p('Tài khoản Admin chỉ dùng tại máy chủ. Colab nhận mã nguồn, snapshot công khai và biên nhận Ed25519 có hạn một giờ, gắn hash tệp/dataset. Chữ ký xác nhận preflight đã kiểm tại máy chủ, không phải truy vấn Supabase trực tiếp từ Colab. Kích hoạt model kiểm tra nguồn còn được duyệt độc lập. Model lưu phiên bản/dataset/hash; suy luận trả nguồn và ghi phiên bản, không ghi nguyên brief vào audit.')
    report.p('Vòng đời trên Admin hỗ trợ tải gói GPU theo snapshot đã duyệt và nhận checkpoint ngành bằng streaming tối đa 450 MB. Kiểm tra HTTP thật tải 469 mẫu/19 lớp, không có credentials trong gói, nhập lặp 362.850.319 byte và giữ nguyên trạng thái registry. Trước đăng ký máy chủ kiểm hash, nguồn và suy luận CPU/GPU. Giao diện Admin/Marketing đã được kiểm ở 1440/390 px, không overflow hoặc lỗi JavaScript.')
    report.h('7. Nghiệp vụ và giới hạn quyền quyết định')
    report.p('Tìm kiếm lọc ngành/nền tảng trước giới hạn nguồn. Gợi ý bộ lọc giữ các ô nhập có thể sửa; tiền được phân biệt theo ngân sách chiến dịch hoặc phí mỗi KOC, chưa tự áp vào báo giá. Phân tích nội dung trả phân bố ngành, cảm xúc, dấu hiệu hỏi mua và cảnh báo có ví dụ nguồn. Dấu hiệu đã mua do bình luận tự kể không xác nhận đơn hàng hoặc conversion rate.')
    report.p('Bản tóm tắt chỉ sử dụng bản đo có nguồn và ngày hợp lệ trong doanh nghiệp của người dùng, không cộng kỳ đo có thể chồng lặp. Chỉ đối chiếu số thực tế với khoảng kịch bản từ snapshot đã duyệt khi kỳ đo khớp kỳ chiến dịch đã duyệt; không lấy kịch bản đang sửa làm baseline. Khoảng kịch bản được ghi nhận không tự trở thành dự báo AI. AI không tự duyệt, đổi quyền hoặc chuyển bước workflow quan trọng.')
    if evidence.get('next_iteration'):
        upcoming=evidence['next_iteration'];selection=upcoming['selection']
        report.p(f'Dataset v3 đã duyệt có {selection["retained_rows"]} caption/{selection["creators"]} tài khoản, thêm {selection["added_rows"]} mẫu vào train và giữ nguyên mọi mẫu/split v2. Chưa train v3 và chưa có chỉ số chất lượng mới; model phục vụ vẫn là v2. Lô tìm bổ sung đã thử 40 URL, có 11 nguồn chính được bộ nhập chấp nhận, 6 bản xem trước đủ điều kiện; rà giữ 3 và loại 3 do vai trò KOC chưa rõ. Năm nguồn còn lại nằm ngoài cửa sổ 365 ngày. Không dùng lượt thu thập trả phí.')
        report.p('Hàng đợi yêu cầu thủ công từ Marketing/Quản lý đã có mã, phân quyền doanh nghiệp, chống gửi lặp, kiểm phiên bản bản ghi và lưu lịch sử. Admin đối chiếu, gắn dataset và model mới train Colab sau lúc gửi yêu cầu; hoàn tất không tự kích hoạt model. PostgreSQL tạm và giao diện bốn vai trò 1440/390 px đã kiểm. Kiểm tra giao diện dùng API fixture có khai báo; migration 026 chưa áp dụng vào Supabase thật do chưa thao tác được SQL Editor, HTTP hiện trả 503 hướng dẫn migration. Chưa nghiệm thu luồng thật hoặc yêu cầu tự động/ngưỡng drift.')
    report.h('8. Các yêu cầu AI chưa đủ bằng chứng nghiệm thu')
    temporal=evidence['temporal_inventory']
    report.p(f'Kiểm kê có {temporal["public_post_observations"]} quan sát bài đăng và {temporal["unique_posts_observed_at_6_to_8_days"]} bài thuộc {temporal["distinct_creators"]} tài khoản được đo ở tuổi 6–8 ngày; chỉ {temporal["target_rows_with_at_least_10_prior_observed_posts"]} mục tiêu có ít nhất 10 bài đã quan sát trước ngày đăng. Target bảy ngày không chứng minh có đủ feature tại thời điểm dự báo; một phần lịch sử chỉ có ngày đo được nguồn khai báo. Chưa phê duyệt đây là dữ liệu forecast.')
    report.table(['Yêu cầu','Bằng chứng còn thiếu'],[
        ['Dự báo views và engagement sau 7 ngày / PF','Đủ feature trước thời điểm dự báo, outcome đúng kỳ, split thời gian có purge, baseline, calibration và coverage khoảng'],
        ['Ranker học từ brief và outcome','Nhãn mức liên quan hoặc campaign outcome thực, đánh giá NDCG@5 và baseline'],
        ['Cảm xúc miền KOC','Tập bình luận KOC có gold độc lập, IAA và Macro-F1 miền đích'],
        ['Intent / risk model','Tập gán nhãn độc lập và precision/recall; hiện mới là luật có nguồn'],
        ['Shadow / drift theo tuần','Thời gian vận hành và các nhãn/outcome mới; chưa có hai tuần shadow được chứng minh'],
    ])
    report.p('Danh mục nghiệm thu được tổng hợp riêng theo tài liệu + mã yêu cầu: 144 mục SRS hệ thống, 33 mục SRS Studio v0.1 và 55 mục đặc tả v3. Tổng 232 mục là số yêu cầu đã trích, không phải số tiêu chí đã đạt. Xem docs/SRS_ACCEPTANCE.csv để tiếp tục đối chiếu từng tiêu chí. Số test phần mềm không thay thế độ chính xác AI hoặc nghiệm thu nghiệp vụ.')
    regression=evidence.get('software_regression',{})
    report.p(f'Hồi quy backend và AI: {regression.get("tests", "chưa ghi")} test, {regression.get("failures", "chưa ghi")} failures, {regression.get("errors", "chưa ghi")} errors. Kết quả này kiểm tra phần mềm; chất lượng model phải đọc từ benchmark và giới hạn đã trình bày.')
    report.h('9. Minh chứng và tái lập')
    report.table(['Thí nghiệm','Run ID','SHA-256 ZIP'],[[key,m['metadata']['run_id'],m['bundle_sha256']] for key,m in experiments.items()])
    report.table(['Dữ liệu','Giá trị'],[['Snapshot 19 ngành v2',evidence['dataset']['dataset_id']],['Digest snapshot',evidence['dataset']['snapshot_digest']],['Metadata đã đối chiếu ZIP','docs/reports/ai/experiments_19_industries.json'],['Danh mục nguồn SRS','docs/SRS_ACCEPTANCE_SOURCES.json']])
    report.code('python -m apps.backend.scripts.attest_ai_dataset <approved.jsonl> --output <input-folder>\npython -m apps.backend.scripts.build_category_gpu_colab --folder <input-folder>\npython -m apps.backend.scripts.build_category_comparison --folder <input-folder>\n# Colab: chọn T4, upload ZIP đã ký, chạy và tải báo cáo/checkpoint\npython -m apps.backend.scripts.install_transformer <model.zip> --sha256 <observed-Colab-hash>\npython -m apps.backend.scripts.verify_transformer_serving <model.zip> <approved.jsonl> --sha256 <hash> --output <verification.json>\npython -m apps.backend.scripts.export_latest_ai_evidence\npython -m apps.backend.scripts.build_ai_report')
    report.h('10. Nguồn tham khảo')
    for title,url in [('ViSoBERT','https://huggingface.co/uitnlp/visobert'),('Multilingual E5 small','https://huggingface.co/intfloat/multilingual-e5-small'),('UIT-VSFC','https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback'),('Logistic Regression','https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html')]:report.p(title+': '+url)
    files=report.save()
    (folder/'metrics.json').write_text(json.dumps({'content_category':category,'sentiment':sentiment},ensure_ascii=False,indent=2),encoding='utf-8')
    with (folder/'per_class_metrics.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['task','split','label','precision','recall','f1','support'])
        for metadata in (category,sentiment):
            for split in ('validation','test'):
                for label,row in metadata['evaluation'][split]['per_class'].items():writer.writerow([metadata['task'],split,label,row['precision'],row['recall'],row['f1-score'],row['support']])
    with (folder/'per_class_metrics_current.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['experiment','split','label','precision','recall','f1','support'])
        for key,metadata in models.items():
            for split in ('validation','test'):
                for label,row in metadata['evaluation'][split]['per_class'].items():writer.writerow([key,split,label,row['precision'],row['recall'],row['f1-score'],row['support']])
    # Exact text artifact checksums must survive Git checkout on both systems.
    for path in folder.iterdir():
        if path.is_file() and path.suffix in ('.json','.csv','.svg'):
            path.write_bytes(path.read_bytes().replace(b'\r\n',b'\n'))
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file() and p.name!='checksums.json'}
    (folder/'checksums.json').write_bytes(json.dumps(hashes,indent=2).encode('utf-8'))
    print(json.dumps({'markdown':str(files[0]),'word':str(files[1]),'experiments':len(experiments),'confusion_matrices_recomputed':True,'active_category':category['run_id']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
