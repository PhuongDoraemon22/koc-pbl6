"""Build Vietnamese thesis material from the downloaded Colab evidence, offline.

No training, credentials, network calls, private captions or database writes.
Run: python -m apps.backend.scripts.build_ai_report
"""
import csv
import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def percent(value):
    return f"{100 * value:.2f}%".replace(".", ",")


def verify_metrics(result):
    matrix = result["confusion_matrix"]["rows_true_columns_predicted"]
    labels = result["confusion_matrix"]["labels"]
    n = sum(map(sum, matrix))
    assert n > 0 and len(labels) == len(matrix)
    assert math.isclose(sum(matrix[i][i] for i in range(len(labels))) / n, result["accuracy"], abs_tol=1e-12)
    f1s = []
    for i, label in enumerate(labels):
        support = sum(matrix[i])
        predicted = sum(row[i] for row in matrix)
        score = 2 * matrix[i][i] / (support + predicted) if support + predicted else 0
        assert support == result["per_class"][label]["support"]
        assert math.isclose(score, result["per_class"][label]["f1-score"], abs_tol=1e-12)
        f1s.append(score)
    assert math.isclose(sum(f1s) / len(f1s), result["macro_f1"], abs_tol=1e-12)


class Report:
    def __init__(self, folder):
        from docx import Document
        from docx.shared import Cm, Pt
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        self.folder = folder
        self.md = []
        self.doc = Document()
        section = self.doc.sections[0]
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.top_margin = section.bottom_margin = Cm(2)
        section.left_margin, section.right_margin = Cm(2.7), Cm(2)
        for name in ("Normal", "Heading 1", "Heading 2", "Heading 3"):
            style = self.doc.styles[name]
            style.font.name = "Times New Roman"
            style.font.size = Pt(12 if name == "Normal" else 14)
            style.paragraph_format.space_after = Pt(6)
            style.paragraph_format.line_spacing = 1.15
        footer = section.footer.paragraphs[0]
        footer.alignment = 1
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), "PAGE")
        footer._p.append(field)
        self.doc.core_properties.title = "KOC.AI — Mô hình AI và thực nghiệm trên Google Colab"
        self.doc.core_properties.author = "Nhóm KOC.AI"

    def h(self, value, level=2):
        self.md.extend(["#" * level + " " + value, ""])
        self.doc.add_heading(value, level=min(level, 3))

    def p(self, value):
        self.md.extend([value, ""])
        self.doc.add_paragraph(value)

    def table(self, headers, rows):
        from docx.shared import Pt
        def cell(value):
            return str(value).replace("|", "\\|").replace("\n", " ")
        self.md += ["| " + " | ".join(map(cell, headers)) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
        self.md += ["| " + " | ".join(map(cell, row)) + " |" for row in rows]
        self.md.append("")
        table = self.doc.add_table(rows=1, cols=len(headers))
        table.style = "Table Grid"
        for target, text in zip(table.rows[0].cells, headers):
            target.text = str(text)
            for run in target.paragraphs[0].runs:
                run.bold = True
        for row in rows:
            for target, text in zip(table.add_row().cells, row):
                target.text = str(text)
        for row in table.rows:
            for target in row.cells:
                for paragraph in target.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(10)
        self.doc.add_paragraph()

    def figure(self, name, caption):
        from docx.shared import Cm
        self.md.extend([f"![{caption}](reports/ai/{name}.png)", "", caption, ""])
        self.doc.add_picture(str(self.folder / (name + ".png")), width=Cm(15.8))
        self.doc.add_paragraph(caption, style="Caption")

    def code(self, value):
        from docx.shared import Pt
        self.md.extend(["```text", value, "```", ""])
        paragraph = self.doc.add_paragraph()
        run = paragraph.add_run(value)
        run.font.name, run.font.size = "Consolas", Pt(9)

    def save(self):
        markdown = ROOT / "docs/AI_EXPERIMENT_REPORT.md"
        markdown.write_text("\n".join(self.md), encoding="utf-8")
        document = self.folder / "BAO_CAO_AI_KOC_AI.docx"
        self.doc.save(document)
        return markdown, document


def figures(models, folder):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none"})
    names = {"content_category": "Phân loại ngành", "sentiment": "Cảm xúc tiếng Việt"}
    def save(fig, name):
        fig.savefig(folder / (name + ".png"), dpi=300, bbox_inches="tight")
        fig.savefig(folder / (name + ".svg"), bbox_inches="tight")
        plt.close(fig)
    for task, model in models.items():
        evaluation = model["evaluation"]
        cm = evaluation["test"]["confusion_matrix"]
        values = np.asarray(cm["rows_true_columns_predicted"])
        support = values.sum(axis=1)
        colors = np.ma.masked_where(np.repeat((support == 0)[:, None], len(support), axis=1), values / np.maximum(support[:, None], 1))
        fig, ax = plt.subplots(figsize=(6.4, 5))
        cmap = plt.get_cmap("Blues").copy()
        cmap.set_bad("#eeeeee")
        ax.imshow(colors, cmap=cmap, vmin=0, vmax=1)
        labels = cm["labels"]
        ax.set_xticks(range(len(labels)), labels, rotation=18, ha="right")
        ax.set_yticks(range(len(labels)), [f"{label} (n={n})" for label, n in zip(labels, support)])
        for i in range(len(labels)):
            for j in range(len(labels)):
                ax.text(j, i, str(values[i,j]) if support[i] else "Không có mẫu", ha="center", va="center", fontsize=9,
                        color="white" if support[i] and values[i,j] / support[i] > .55 else "black")
        ax.set(xlabel="Nhãn dự đoán", ylabel="Nhãn thực", title=names[task] + " — ma trận nhầm lẫn test")
        fig.tight_layout()
        save(fig, task + "_confusion")
        splits = evaluation.get("splits") or {key:value["labels"] for key,value in evaluation["quality"]["splits"].items()}
        fig, ax = plt.subplots(figsize=(7.5, 4.3))
        bottom = np.zeros(3)
        for label, color in zip(labels, ("#5277ae", "#ca8c62", "#649d86")):
            counts = np.asarray([splits[s].get(label, 0) for s in ("train", "validation", "test")])
            ax.bar(["Train", "Validation", "Test"], counts, bottom=bottom, label=label, color=color)
            for x, (n, base) in enumerate(zip(counts, bottom)):
                if n: ax.text(x, base + n / 2, str(n), ha="center", va="center", fontsize=9)
            bottom += counts
        ax.set(title=names[task] + " — phân bố nhãn", ylabel="Số mẫu")
        ax.legend(loc="upper right")
        fig.tight_layout()
        save(fig, task + "_distribution")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for ax, (task, model) in zip(axes, models.items()):
        result = model["evaluation"]["test"]
        baseline = result["majority_baseline"]
        x = np.arange(2)
        ax.bar(x-.18, [baseline[k]*100 for k in ("accuracy","macro_f1")], .36, label="Đa số", color="#b8bdc5")
        bars = ax.bar(x+.18, [result[k]*100 for k in ("accuracy","macro_f1")], .36, label="Model Colab", color="#5277ae")
        ax.bar_label(bars, fmt="%.2f", padding=3)
        ax.set(xticks=x, xticklabels=["Accuracy", "Macro-F1"], ylim=(0,105), title=names[task], ylabel="%")
        ax.legend(loc="upper right")
    fig.tight_layout()
    save(fig, "test_metrics")


def main():
    if (ROOT/'docs/reports/ai/experiments_19_industries.json').is_file():
        from apps.backend.scripts.build_latest_ai_report import main as latest
        return latest()
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    folder = ROOT / "docs/reports/ai"
    folder.mkdir(parents=True, exist_ok=True)
    models = load("data/reports/ai-colab-training-report.json")
    assert models == load("test-results/colab-vietnam/ai-training-report.from-colab.json")
    deployment = load("data/reports/ai-colab-deployment.json")
    bundle = ROOT / "test-results/colab-vietnam/koc-ai-models-from-colab.zip"
    assert hashlib.sha256(bundle.read_bytes()).hexdigest() == deployment["bundle_sha256"]
    with zipfile.ZipFile(bundle) as archive:
        artifacts = {task:json.loads(archive.read(task + ".json")) for task in models}
    for task, model in models.items():
        assert model["training_environment"] == "google_colab" and artifacts[task]["metadata"] == model
        for split in ("validation", "test"):
            verify_metrics(model["evaluation"][split])
            verify_metrics(model["evaluation"][split]["majority_baseline"])
    category, sentiment = models["content_category"], models["sentiment"]
    temporal = load("data/reports/ai-temporal-inventory.json")
    quality = category["evaluation"]["quality"]["splits"]
    senti_splits = sentiment["evaluation"]["splits"]
    figures(models, folder)
    (folder / "metrics.json").write_text(json.dumps(models,ensure_ascii=False,indent=2),encoding="utf-8")
    with (folder / "per_class_metrics.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["task","split","label","precision","recall","f1","support"])
        for task, model in models.items():
            for split in ("validation", "test"):
                for label, row in model["evaluation"][split]["per_class"].items():
                    writer.writerow([task,split,label,row['precision'],row['recall'],row['f1-score'],row['support']])
    report = Report(folder)
    report.h("KOC.AI — Mô hình AI và thực nghiệm trên Google Colab",1)
    report.p("Tài liệu phục vụ phần phương pháp, thực nghiệm và đánh giá của báo cáo đồ án. Số liệu lấy từ ZIP model, báo cáo và notebook đã chạy thật ngày 15/12/2026. Nội dung mô tả phiên bản đang triển khai; phần mobile do thành viên khác phụ trách. Tài liệu không thay thế toàn bộ báo cáo đồ án.")
    report.h("1. Bài toán và các thành phần đã triển khai")
    report.table(["Thành phần","Phương pháp thực tế","Có train trong đồ án?"],[
        ["Phân loại ngành caption","E5 multilingual cố định + Logistic Regression đa lớp","Có: train đầu phân loại; không fine-tune encoder"],
        ["Cảm xúc tiếng Việt","TF-IDF ký tự + Logistic Regression đa lớp","Có: train vectorizer và bộ phân loại"],
        ["Tìm KOC / truy hồi chiến dịch","intfloat/multilingual-e5-small + cosine","Dùng encoder pretrained; chưa train ranker"],
        ["Tối ưu đội hình","Quy hoạch động 0/1 theo ngân sách và ràng buộc","Thuật toán tối ưu, không phải model cần train"],
        ["Tuân thủ / khung brief","Quy tắc thương hiệu / template từ thông tin chiến dịch","Chưa có model vi phạm hoặc LLM sinh văn bản"],
        ["ER / PF / Fit","Pipeline Ridge trên log ER; chỉ tính chỉ số khi đủ nguồn","Chưa train ER; không có kết quả dự báo được nghiệm thu"],
    ])
    report.p("Trong báo cáo, thuật ngữ ‘huấn luyện model’ chỉ dùng cho hai bộ phân loại. Việc tải encoder E5 và tạo embedding không có nghĩa nhóm đã huấn luyện E5 từ đầu hoặc fine-tune Transformer. Các hướng PhoBERT, LightGBM, LGBMRanker và LLM chưa được triển khai, do đó không được đưa vào danh sách model đã train.")
    report.h("2. Nguồn dữ liệu và phạm vi sử dụng")
    report.p(f"Kiểm kê Supabase ghi nhận {temporal['non_demo_profiles']} hồ sơ không mang cờ demo và {temporal['post_observations']:,} lượt quan sát bài đăng. Các mốc quan sát trải từ 21/10 đến 15/12/2026 nhưng chỉ có {len(temporal['observation_days'])} ngày rời rạc; mỗi KOC có một hoặc hai ngày quan sát. Đợt bổ sung 14–15/12 gồm bốn tác vụ thành công, 396 bản ghi bài và 85 bình luận. Đây không phải số mẫu huấn luyện của hai model.")
    report.p("Nguồn KOC thô giữ timestamp, URL nguồn và cờ loại khỏi training. Bộ ngành dùng snapshot riêng đã duyệt, không tự dùng toàn bộ kho thô. Nhãn ban đầu có thể được gợi ý từ ngành hồ sơ KOC rồi kiểm tra trong workspace Admin; log duyệt không phải bằng chứng về một hội đồng gán nhãn độc lập. Chưa đo độ đồng thuận giữa nhiều người gán nhãn.")
    report.h("2.1. Dataset ngành caption")
    report.p("Snapshot v2 gồm 528 caption của 11 KOC, ba lớp Mỹ phẩm, Quần áo nam và Thời trang nữ. Chia theo KOC, giữ nguyên snapshot đã duyệt: cùng một KOC không xuất hiện ở nhiều tập. Thứ tự nhóm được xác định trong SQL bằng hash ổn định; không chia ngẫu nhiên từng caption và không thay đổi split sau khi xem kết quả.")
    report.table(["Tập","Số caption","Số KOC","Mỹ phẩm","Quần áo nam","Thời trang nữ"],[[s,quality[s]['samples'],quality[s]['kocs'],*[quality[s]['labels'].get(label,0) for label in category['evaluation']['quality']['labels']]] for s in ('train','validation','test')])
    report.figure("content_category_distribution","Hình 1. Phân bố nhãn ngành; validation chỉ có Mỹ phẩm, test không có Quần áo nam.")
    report.p("Tỷ lệ mẫu thực tế xấp xỉ 80,5% / 5,5% / 14,0%, không được ghi thành 70/15/15 ở mức caption. Việc phân nhóm KOC làm tỷ lệ mẫu lệch nhau. Thiếu lớp trong validation/test là hạn chế lớn của lượt thử nghiệm này.")
    report.h("2.2. Dataset cảm xúc UIT-VSFC")
    report.p("UIT-VSFC là dữ liệu phản hồi sinh viên tiếng Việt do nhóm tác giả công bố [2]. Dùng nhãn gốc 0 = negative, 1 = neutral, 2 = positive. Giữ các tập do tác giả cung cấp; sau chuẩn hóa/khử trùng còn 16.174 câu. Một câu trùng bị loại khỏi train; không chuyển câu test sang train.")
    report.table(["Tập","Tổng","Negative","Neutral","Positive"],[[s,sum(senti_splits[s].values()),*[senti_splits[s].get(label,0) for label in ('negative','neutral','positive')]] for s in ('train','validation','test')])
    report.figure("sentiment_distribution","Hình 2. Phân bố cảm xúc; lớp neutral có ít mẫu hơn hai lớp còn lại.")
    report.p("Khử trùng dùng hash của văn bản đã chuẩn hóa, ưu tiên giữ test rồi validation rồi train. Không dùng nhãn để chọn câu bị xóa. Dataset card ghi giấy phép unknown [2]; tài liệu này ghi nguồn phục vụ thực nghiệm, không coi đó là giấy phép thương mại. Miền phản hồi sinh viên khác miền bình luận KOC; kết quả UIT-VSFC không phải độ chính xác trên bình luận TikTok.")
    report.h("3. Tiền xử lý và biểu diễn")
    report.p("Chuẩn hóa Unicode NFC, gom khoảng trắng và chuyển chữ thường. Nhánh E5 và nhánh cảm xúc thay URL/mention bằng ký hiệu chung; phần chuẩn bị dữ liệu cảm xúc che email, số điện thoại và tài khoản. Giữ dấu tiếng Việt và từ phủ định. Hàm bỏ dấu chỉ phục vụ đối chiếu tên ngành, không dùng để bỏ dấu toàn bộ dữ liệu huấn luyện. Baseline caption dùng NFC, khoảng trắng và chữ thường; không có bước tách từ PhoBERT/VnCoreNLP.")
    report.p("Nhánh cảm xúc dùng TfidfVectorizer với analyzer=char_wb, ngram_range=(3,5), max_features=50000 và sublinear_tf=True. Vectorizer chỉ fit trên train; validation/test chỉ transform. Đặc trưng ký tự giúp tiếp nhận các biến thể viết ngắn, nhưng chưa có thực nghiệm riêng chứng minh khả năng xử lý tiếng lóng KOC.")
    vocabulary = len(artifacts['sentiment']['vectorizer']['vocabulary'])
    report.p(f"Số đặc trưng TF-IDF thực tế trong artifact cảm xúc: {vocabulary:,}; 50.000 là giới hạn cấu hình, không phải luôn là số đặc trưng đã học.")
    report.p("E5-small là encoder đa ngôn ngữ 12 lớp với embedding 384 chiều, model card ghi MIT [1]. Dự án chạy bản ONNX qua FastEmbed. Phân loại dùng prefix ‘query:’; truy hồi dùng ‘query:’ cho brief/câu hỏi và ‘passage:’ cho nội dung nguồn. Văn bản dài được chia khoảng 650 ký tự, tối đa tám đoạn; lấy trung bình vector rồi chuẩn hóa L2. Các giới hạn này là lựa chọn triển khai của dự án.")
    report.h("4. Mô hình và cấu hình huấn luyện")
    report.p("Logistic Regression đa lớp học trọng số W và bias b trên biểu diễn đầu vào. Xác suất nhãn tính theo softmax: p(y=k|x)=exp(w_k·x+b_k)/Σ_j exp(w_j·x+b_j). Hàm mục tiêu kết hợp lỗi phân loại có trọng số lớp và regularization L2. C điều khiển nghịch mức regularization theo scikit-learn [3]. Xác suất chưa được hiệu chỉnh; không diễn giải thành xác suất thành công của chiến dịch hoặc điểm Fit.")
    report.table(["Thông số","Ngành trên E5","Cảm xúc trên TF-IDF"],[
        ["Bộ phân loại","LogisticRegression","LogisticRegression"], ["Biểu diễn","384 chiều; E5 giữ cố định",f"{vocabulary:,} đặc trưng ký tự"],
        ["C thử nghiệm","0.5, 1, 2, 4, 8, 16","0.5, 1, 2, 4"], ["C được chọn",category['evaluation']['selection']['chosen_C'],sentiment['evaluation']['selection']['chosen_C']],
        ["class_weight","balanced","balanced"],["max_iter","1000","1000"],["random_state","42","42"],
        ["Solver / regularization","lbfgs / L2 (mặc định sklearn 1.6.1)","lbfgs / L2 (mặc định sklearn 1.6.1)"],
        ["Chọn model","Macro-F1 validation","Macro-F1 validation"],["Fit lại trên validation/test","Không","Không"],
    ])
    report.p("max_iter=1000 là giới hạn số vòng lặp của bộ giải tối ưu, không phải 1.000 epoch của mạng Transformer. Không báo cáo learning rate, batch size SGD hay GPU fine-tuning vì lượt train này không có các bước đó. Batch embedding bằng tám đoạn là cấu hình suy luận, không phải batch huấn luyện Logistic Regression.")
    comparison = category['evaluation']['selection']['comparison']
    report.p(f"Với ngành caption, thử cả baseline TF-IDF + Logistic Regression và đầu phân loại trên E5 trên cùng snapshot. Macro-F1 validation tốt nhất của TF-IDF là {percent(comparison['tfidf_validation_macro_f1'])}, E5 là {percent(comparison['e5_validation_macro_f1'])}; chọn E5 theo validation. Các C của đầu E5 cho cùng kết quả trên tập validation nhỏ, nên giữ C=0.5 là cấu hình đạt tốt nhất đầu tiên. Không dùng test để chọn C hoặc chọn thuật toán.")
    report.h("5. Quy trình thực thi trên Google Colab")
    report.p("Notebook chạy thật trên runtime CPU Google Compute Engine. Tám ô code gồm: upload gói đã chọn; cài thư viện; kiểm tra dataset/split; xác thực Admin bằng nhập ẩn/Secrets; train ngành; train cảm xúc; kiểm tra dữ liệu dự báo; xuất ZIP và báo cáo. Ô dự báo chạy xong nhưng bỏ qua huấn luyện vì không có forecast-er.json hợp lệ; execution_count có giá trị không có nghĩa mọi tác vụ đã được train.")
    report.code("Upload code + approved JSONL + UIT-VSFC\n→ Verify snapshot trên Supabase\n→ Fit trên train\n→ Chọn C/thuật toán bằng validation\n→ Đánh giá test của model được chọn\n→ Verify snapshot lần nữa\n→ Xuất JSON weights + metadata + SHA-256\n→ Admin nhập ZIP và kích hoạt pilot")
    report.p("Snapshot ngành được xác minh trước và sau fitting, rồi kiểm tra lại trước export. Mật khẩu/token không nằm trong notebook nguồn hoặc model. Metadata hai tác vụ ghi scikit-learn 1.6.1, NumPy 2.4.6, SciPy 1.16.3. Không lưu đầy đủ cấu hình CPU, tổng thời gian huấn luyện hoặc lịch sử loss theo vòng lặp, nên không tạo số liệu cho những mục chưa được đo.")
    report.h("6. Thước đo và kết quả")
    report.p("Accuracy = số dự đoán đúng / tổng mẫu. Precision_k = TP_k/(TP_k+FP_k); Recall_k = TP_k/(TP_k+FN_k); F1_k = 2·Precision_k·Recall_k/(Precision_k+Recall_k). Macro-F1 lấy trung bình đều trên danh sách lớp khai báo; weighted-F1 tính theo support. Khi mẫu số bằng 0, triển khai dùng zero_division=0. Đối với ngành, lớp nam vắng trong test vẫn tham gia Macro-F1 với F1 bằng 0; điều này không cung cấp bằng chứng đánh giá lớp nam.")
    report.table(["Tác vụ / tập","Accuracy","Macro-F1","Weighted-F1"],[[('Ngành' if task=='content_category' else 'Cảm xúc')+' / '+s,*[percent(m['evaluation'][s][k]) for k in ('accuracy','macro_f1','weighted_f1')]] for task,m in models.items() for s in ('validation','test')])
    report.table(["Tác vụ / test","Model Accuracy","Đa số Accuracy","Model Macro-F1","Đa số Macro-F1"],[[('Ngành' if task=='content_category' else 'Cảm xúc'),percent(m['evaluation']['test']['accuracy']),percent(m['evaluation']['test']['majority_baseline']['accuracy']),percent(m['evaluation']['test']['macro_f1']),percent(m['evaluation']['test']['majority_baseline']['macro_f1'])] for task,m in models.items()])
    report.figure("test_metrics","Hình 3. So sánh model với baseline luôn chọn lớp nhiều nhất trên cùng tập test.")
    for task, model in models.items():
        report.h("6.1. Phân loại ngành" if task=='content_category' else "6.2. Phân tích cảm xúc")
        report.table(["Lớp","Precision","Recall","F1","Support"],[[label,*[percent(row[k]) for k in ('precision','recall','f1-score')],row['support']] for label,row in model['evaluation']['test']['per_class'].items()])
        report.figure(task+'_confusion',"Hình 4. Ma trận nhầm lẫn ngành; hàng không có mẫu được tô xám." if task=='content_category' else "Hình 5. Ma trận nhầm lẫn cảm xúc UIT-VSFC. Hàng là nhãn thực, cột là dự đoán; số trong ô là số câu.")
    report.p("Phân loại ngành đạt Accuracy test 79,73% và Macro-F1 51,08%; chưa đủ để kết luận tổng quát cho mọi ngành KOC Việt Nam. Validation chỉ có Mỹ phẩm, nên baseline đa số đạt Accuracy 100% và Macro-F1 33,33%, còn đầu E5 đạt 89,66% và 31,52%. Đây là bằng chứng rằng validation hiện tại chưa đại diện cho bài toán ba ngành, dù E5 tốt hơn baseline TF-IDF trong lượt so sánh.")
    report.p("Cảm xúc đạt Accuracy 84,55%, Macro-F1 71,56% trên test UIT-VSFC. F1 neutral chỉ khoảng 37,43%, thấp hơn negative/positive. Cần đánh giá độc lập trên bình luận KOC và cải thiện lớp ít mẫu. Không so trực tiếp số liệu này với kết quả công bố khác nếu khác thước đo, split hoặc quy trình xử lý.")
    report.h("7. Tích hợp vào chức năng web")
    report.p("Encoder E5 mã hóa brief và tối đa 20 bài mỗi KOC trong lượt gợi ý; xếp hạng theo trung bình ba cosine cao nhất. Chưa có nhãn liên quan brief độc lập để đo Recall@K/NDCG. Phân tích hồ sơ dùng tối đa 50 caption và 100 bình luận theo phạm vi nguồn. Ngành/cảm xúc là các thành phần tham khảo, không tự chốt phí, duyệt hồ sơ hoặc đăng bài.")
    report.p("Tối ưu đội hình dùng quy hoạch động 0/1, ràng buộc ngân sách, số người, tỷ trọng phí và ngành. Hồ sơ thiếu phí không được coi là miễn phí. Người dùng xác nhận shortlist, kiểm tra bản nháp kịch bản và lưu theo nghiệp vụ có kiểm tra phiên bản. Nội dung được đối chiếu quy tắc thương hiệu; brief được dựng từ template, không phải văn bản sinh bởi ChatGPT/Gemini/PhoBERT.")
    report.p("Model xuất dưới dạng trọng số JSON, không nhận pickle/joblib từ giao diện. Registry Supabase chỉ định phiên bản active cho từng tác vụ; máy chủ kiểm tra file local và nguồn snapshot còn hiệu lực. Thu hồi dataset khiến model liên quan không còn phục vụ. Encoder Colab và máy chủ phải khớp fingerprint trọng số/tokenizer.")
    report.table(["Tác vụ","Run ID","Thuật toán","Mức sử dụng"],[[task,m['run_id'],m['algorithm'],m['quality_tier']] for task,m in models.items()])
    report.p("Kiểm tra suy luận trên 80 caption và 85 bình luận KOC thật xác nhận pipeline chạy được và điểm hữu hạn. Những câu này chưa có nhãn kiểm thử độc lập, nên không dùng để tính accuracy hoặc thay thế kết quả UIT-VSFC. Kiểm thử nghiệp vụ dùng database tạm; không dùng kết quả fixture làm bằng chứng chất lượng ML.")
    report.h("8. Dự báo ER và phần chưa hoàn tất")
    report.p("Đã có pipeline Ridge Regression trên log ER, chọn regularization bằng MAE validation, chia thời gian và loại vùng chồng kỳ đo bảy ngày. Chưa có model ER đã train/active. Pipeline yêu cầu ít nhất 90 cặp feature/outcome thật từ ba KOC, feature được biết trước thời điểm dự báo và outcome đo sau khoảng bảy ngày, không chứa demo; sau chia tập vẫn cần đủ mẫu từng tập.")
    report.p("Kiểm kê hiện chỉ thấy một cặp ngày ứng viên cách nhau 6–8 ngày, chưa xác minh đủ feature/outcome. Chờ thêm bảy ngày không tự bảo đảm đủ dữ liệu. Trang web giữ riêng ER lịch sử, không gọi nó là dự báo, không tự điền PF/Fit và không suy doanh thu/đơn hàng từ ER. Trong báo cáo phải ghi đây là phần chưa được nghiệm thu, không trình bày biểu đồ dự báo hoặc sai số model ER chưa tồn tại.")
    report.h("9. Giới hạn và hướng cải thiện có thể kiểm chứng")
    report.p("Ưu tiên bổ sung nhiều KOC cho từng ngành, gán nhãn caption đúng nội dung và tạo snapshot mới có đủ lớp ở train/validation/test. Không sửa split của snapshot đã duyệt để làm đẹp chỉ số. Tạo tập bình luận KOC có nhãn độc lập, báo cáo từng lớp và sai số; bổ sung tập brief có nhãn liên quan để đo truy hồi. Thu thập lặp cùng KOC theo lịch đo xác định để chuẩn bị dự báo. Chỉ triển khai model mới khi kiểm tra dữ liệu và so baseline phù hợp.")
    report.p("Hai model phân loại đang ở mức pilot. Chưa đánh giá khoảng tin cậy, hiệu chỉnh xác suất, drift theo thời gian, tính công bằng giữa ngành hoặc chất lượng production. Không gọi model pretrained là model tự train; không dùng số lượng test phần mềm để tuyên bố độ chính xác AI.")
    report.h("10. Minh chứng và cách tái lập")
    report.table(["Minh chứng","Giá trị"],[
        ["Notebook thực thi","test-results/colab-vietnam/koc_ai_vietnam_colab.executed.ipynb"],
        ["Báo cáo gốc Colab","test-results/colab-vietnam/ai-training-report.from-colab.json"],
        ["Gói model",str(bundle.relative_to(ROOT))],
        ["SHA-256 gói model",deployment['bundle_sha256']],
        ["Snapshot ngành",category['datasets'][0]['id']],
        ["Digest snapshot",category['datasets'][0]['snapshot_digest']],
        ["Fingerprint encoder",category['encoder_fingerprint']],
        ["Số liệu xuất kèm","docs/reports/ai/metrics.json; per_class_metrics.csv"],
    ])
    report.code("python -m packages.ai_core.colab --vietnam-suite\n# Mở notebook, upload gói mã + snapshot được duyệt + sentiment-vsfc.json\n# Xác thực nhập ẩn; chạy các ô; tải ZIP model/báo cáo\n# Admin → Dữ liệu AI → Model & Colab → nhập ZIP → xem giới hạn → kích hoạt pilot\npython -m apps.backend.scripts.build_ai_report")
    report.p("Generator báo cáo đọc lại ma trận nhầm lẫn để kiểm tra Accuracy/Macro-F1/support, so metadata với ZIP và đối chiếu SHA-256 gói triển khai. Generator không train lại model, gọi Supabase hay đọc file mật khẩu. Nếu nguồn bằng chứng thay đổi thì cần tạo lại báo cáo và cập nhật kết luận.")
    report.h("11. Đoạn tóm tắt có thể đưa vào báo cáo")
    report.p("Đồ án KOC.AI tích hợp hai mô hình phân loại phục vụ quản lý và phân tích nội dung tiếng Việt. Với phân loại ngành, hệ thống sử dụng biểu diễn 384 chiều của encoder multilingual-e5-small được giữ cố định, kết hợp bộ phân loại Logistic Regression học trên snapshot 528 caption thuộc 11 KOC. Với cảm xúc, hệ thống học TF-IDF ký tự và Logistic Regression trên 16.174 câu UIT-VSFC sau xử lý trùng. Cả hai tác vụ được huấn luyện trên Google Colab, chọn cấu hình bằng validation và đánh giá trên test tách biệt. Mô hình ngành đạt Accuracy 79,73%, Macro-F1 51,08%; mô hình cảm xúc đạt 84,55% và 71,56%. Kết quả còn giới hạn bởi độ bao phủ lớp của tập ngành và khác biệt miền giữa phản hồi sinh viên với bình luận KOC, do đó được triển khai ở mức thử nghiệm. Kết quả AI có nguồn, phiên bản và được đưa qua các bước xác nhận nghiệp vụ; con người giữ quyền quyết định. Dự báo ER chưa được huấn luyện vì chưa đủ cặp đo theo thời gian và không được trình bày như một kết quả đã hoàn thành.")
    report.h("12. Tài liệu tham khảo")
    for label,url in [
        ("[1] intfloat. Model card multilingual-e5-small; cấu trúc, prefix và giấy phép.","https://huggingface.co/intfloat/multilingual-e5-small"),
        ("[2] UIT NLP. Vietnamese Students’ Feedback Corpus; nhãn và nguồn dữ liệu.","https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback"),
        ("[3] scikit-learn 1.6.1. LogisticRegression.","https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LogisticRegression.html"),
        ("[4] scikit-learn 1.6.1. TfidfVectorizer.","https://scikit-learn.org/1.6/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html"),
    ]: report.p(label+" "+url+" (đối chiếu ngày 15/12/2026).")
    files = report.save()
    manifest = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file() and p.name != 'checksums.json'}
    (folder / 'checksums.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({'markdown':str(files[0]),'word':str(files[1]),'figures':5,'metrics_verified':True,'source_sha256':deployment['bundle_sha256']},ensure_ascii=False))


if __name__ == '__main__':
    main()
