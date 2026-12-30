"""python -m packages.ai_core {inspect,train,smoke-test}."""

import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from uuid import UUID

from .datasets import DatasetError, load_dataset

ROOT = Path(__file__).resolve().parents[2]


def parser():
    cli = argparse.ArgumentParser(
        description="Huấn luyện phân loại ngành từ snapshot caption đã duyệt."
    )
    commands = cli.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser(
        "inspect",
        help="Kiểm tra JSONL và phân bố lớp, chưa xác minh quyền sử dụng online.",
    )
    inspect.add_argument("dataset", type=Path)
    train = commands.add_parser(
        "train", help="Xác minh snapshot với Supabase và huấn luyện model thử nghiệm."
    )
    train.add_argument(
        "dataset",
        type=Path,
        nargs="?",
        help="JSONL đã xuất; bỏ qua để tải trực tiếp bằng --dataset-id.",
    )
    train.add_argument(
        "--dataset-id",
        type=UUID,
        help="UUID dataset (bắt buộc cho bản xuất cũ chưa có ID).",
    )
    train.add_argument("--env-file", type=Path, default=ROOT / ".env")
    train.add_argument(
        "--email", help="Email Admin đã tạo dataset; mật khẩu được nhập ẩn."
    )
    train.add_argument(
        "--model-root", type=Path, default=ROOT / "data/models/content_category"
    )
    train.add_argument(
        "--report-root", type=Path, default=ROOT / "data/reports/content_category"
    )
    train.add_argument("--seed", type=int, default=42)
    train.add_argument("--similar-creators", action="store_true",
                       help="Huấn luyện mô hình tìm KOC tương tự trên GPU OpenCL với E5 cục bộ.")
    smoke = commands.add_parser(
        "smoke-test",
        help="Chạy dữ liệu tổng hợp trong test-results, không gọi Supabase.",
    )
    smoke.add_argument(
        "--output-dir", type=Path, default=ROOT / "test-results/ai-training-smoke"
    )
    return cli


def run(args):
    if args.command == "inspect":
        dataset = load_dataset(args.dataset)
        return {
            "dataset": dataset.manifest,
            "approval_verified_online": False,
            "quality": dataset.summary(),
            "file_sha256": dataset.file_sha256,
        }

    from .training import train

    if args.command == "smoke-test":
        from .smoke import synthetic_dataset

        return train(
            synthetic_dataset(),
            lambda: {"status": "synthetic_only", "approval_verified_online": False},
            model_root=args.output_dir / "models",
            report_root=args.output_dir / "reports",
            synthetic=True,
        )

    from dotenv import dotenv_values

    from .remote import ApprovedDatasetClient

    dataset = load_dataset(args.dataset) if args.dataset else None
    dataset_id = args.dataset_id or (
        dataset.manifest.get("dataset_id") if dataset else None
    )
    if not dataset_id:
        raise DatasetError(
            "Cần --dataset-id UUID hoặc tệp xuất mới có dataset_id trong manifest."
        )
    values = {**dotenv_values(args.env_file), **os.environ}
    url = values.get("SUPABASE_URL", "")
    key = values.get("SUPABASE_PUBLISHABLE_KEY") or values.get("SUPABASE_ANON_KEY", "")
    with ApprovedDatasetClient(url, key) as remote:
        token = values.get("AI_TRAINING_ACCESS_TOKEN")
        email = args.email or values.get("AI_TRAINING_EMAIL")
        password = values.get("AI_TRAINING_PASSWORD")
        if not token:
            if not email:
                if not sys.stdin.isatty():
                    raise DatasetError(
                        "Cần --email hoặc AI_TRAINING_ACCESS_TOKEN khi chạy không tương tác."
                    )
                email = input("Email Admin sở hữu dataset: ").strip()
            if not password:
                if not sys.stdin.isatty():
                    raise DatasetError(
                        "Cần AI_TRAINING_PASSWORD hoặc AI_TRAINING_ACCESS_TOKEN khi chạy không tương tác."
                    )
                password = getpass.getpass("Mật khẩu Admin: ")
        remote.authenticate(access_token=token, email=email, password=password)
        if dataset is None:
            dataset = remote.export(dataset_id)
        if args.similar_creators:
            from .runtime import SemanticEncoder
            from .similar_creators import VERSION
            from .train_similar_creators import train as train_neighbours

            encoder = SemanticEncoder(ROOT / (values.get("AI_ENCODER_DIR") or "data/models/embedding"), enabled=True)
            output = ROOT / (values.get("MODEL_REGISTRY_DIR") or "data/models") / "discovery" / (VERSION + ".json")
            if str(dataset_id) != dataset.manifest.get("dataset_id"):
                raise DatasetError("Cần bản xuất có ID khớp với dataset đã duyệt.")
            try:
                return train_neighbours(dataset, encoder, remote.verify, output)
            except ModuleNotFoundError as error:
                raise DatasetError(f"Thiếu thư viện {error.name}. Huấn luyện GPU cần pyopencl và trình điều khiển OpenCL.") from error
            except ValueError as error:
                raise DatasetError(str(error)) from error
        return train(
            dataset,
            lambda: remote.verify(dataset, dataset_id),
            model_root=args.model_root,
            report_root=args.report_root,
            seed=args.seed,
        )


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = run(args)
    except ModuleNotFoundError:
        print(
            "Thiếu thư viện AI. Chạy: python -m pip install -r packages/ai_core/requirements.txt",
            file=sys.stderr,
        )
        return 2
    except (DatasetError, OSError, EOFError) as error:
        print(f"Lỗi: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
