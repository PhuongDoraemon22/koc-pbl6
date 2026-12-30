"""Optional offline GPU training for the discovery screen. Requires pyopencl and an approved snapshot."""

from collections import defaultdict
from datetime import UTC, datetime
import json

import numpy as np

from .similar_creators import VERSION, MAX_POSTS, creator_scores, unit


def fit_gpu(vectors, labels):
    import pyopencl as cl

    devices = [d for p in cl.get_platforms() for d in p.get_devices(device_type=cl.device_type.GPU)]
    if not devices:
        raise ValueError("Không tìm thấy GPU OpenCL để huấn luyện.")
    device = max(devices, key=lambda d: (not d.host_unified_memory, d.global_mem_size))
    context = cl.Context([device])
    queue = cl.CommandQueue(context)
    center = vectors.mean(axis=0)
    x = np.ascontiguousarray(unit(vectors - center), dtype=np.float32)
    classes, index = np.unique(labels, return_inverse=True)
    y = np.eye(len(classes), dtype=np.float32)[index]
    n, dims = x.shape
    if dims != 384 or len(classes) != 19:
        raise ValueError("Cần đúng 19 ngành và đặc trưng E5 384 chiều.")
    weights = np.zeros((dims, len(classes)), dtype=np.float32)
    program = cl.Program(context, """
        __kernel void residual(__global const float *x, __global const float *w,
                               __global const float *y, __global float *err) {
            int i=get_global_id(0), k=get_global_id(1);
            float r=-y[i*19+k];
            for(int j=0;j<384;j++) r+=x[i*384+j]*w[j*19+k];
            err[i*19+k]=r;
        }
        __kernel void step(__global const float *x, __global float *w,
                           __global const float *err, int n, float lr) {
            int j=get_global_id(0), k=get_global_id(1);
            float g=w[j*19+k];
            for(int i=0;i<n;i++) g+=x[i*384+j]*err[i*19+k];
            w[j*19+k]-=lr*g;
        }
    """).build()
    mf = cl.mem_flags
    def buf(a):
        return cl.Buffer(context, mf.READ_WRITE | mf.COPY_HOST_PTR, hostbuf=a)
    bx, by, bw = buf(x), buf(y), buf(weights)
    error = cl.Buffer(context, mf.READ_WRITE, y.nbytes)
    lr = np.float32(1 / (1 + np.linalg.norm(x, 2) ** 2))
    residual, step = program.residual, program.step
    for _ in range(200):
        residual(queue, y.shape, None, bx, bw, by, error)
        step(queue, weights.shape, None, bx, bw, error, np.int32(n), lr)
    cl.enqueue_copy(queue, weights, bw).wait()
    if not np.isfinite(weights).all():
        raise ValueError("Trọng số không hợp lệ.")
    return {"weights": weights, "center": center, "device": device.name, "classes": classes.tolist()}


def groups(samples, vectors):
    creators = defaultdict(list)
    for sample, vector in zip(samples, vectors, strict=True):
        creators[sample.koc_id].append((sample, vector))
    matrix, labels = [], []
    for posts in creators.values():
        recent = sorted(posts, key=lambda item: item[0].source["published_at"], reverse=True)[:MAX_POSTS]
        matrix.append(np.mean([v for _, v in recent], axis=0))
        labels.append({s.label for s, _ in recent})
    return np.stack(matrix), labels


def train(dataset, encoder, verify, output):
    """Use only train for fitting. Each held-out KOC retrieves distinct train KOCs."""
    source = verify(dataset, dataset.manifest["dataset_id"])
    train_rows, val_rows = dataset.subset("train"), dataset.subset("validation")
    if dataset.manifest["task"] != "content_category" or (
        {s.koc_id for s in train_rows} & {s.koc_id for s in val_rows}
    ):
        raise ValueError("Cần tách KOC train và validation theo ngành hàng.")
    vectors = encoder.embeddings([s.text for s in train_rows])
    head = fit_gpu(vectors, [s.label for s in train_rows])
    gallery, labels = groups(train_rows, vectors)
    queries, truth = groups(val_rows, encoder.embeddings([s.text for s in val_rows]))
    report = {}
    for name, projection in (("e5", None), ("hybrid", head)):
        matches = []
        for query, target in zip(queries, truth):
            scores = creator_scores(query, gallery, projection)
            order = np.argsort(-scores, kind="stable")[:3]
            matches.append([bool(target & labels[i]) for i in order])
        report[name] = {"hit_at_1": float(np.mean(np.array(matches)[:, 0])),
                        "precision_at_3": float(np.mean(matches)),
                        "hit_at_3": float(np.mean(np.any(matches, axis=1)))}
    verify(dataset, dataset.manifest["dataset_id"])
    result = {"version": VERSION, "trained_at": datetime.now(UTC).isoformat(),
              "device": head["device"], "classes": head["classes"],
              "dataset": {"kind": "approved_snapshot", "id": source["dataset_id"],
                          "snapshot_digest": source["snapshot_digest"], "content_sha256": source["content_sha256"]},
              "fingerprint": encoder.status()["fingerprint"], "train_samples": len(train_rows),
              "gallery_kocs": len(gallery), "validation_kocs": len(queries), "validation": report}
    output.parent.mkdir(parents=True, exist_ok=True)
    if (report["hybrid"]["precision_at_3"] <= report["e5"]["precision_at_3"]
            or report["hybrid"]["hit_at_1"] < report["e5"]["hit_at_1"]):
        return {**result, "saved": False}
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps({**result, "weights": head["weights"].tolist(),
                                     "center": head["center"].tolist()}, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temporary.replace(output)
    return {**result, "saved": True}
