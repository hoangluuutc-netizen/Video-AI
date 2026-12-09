from dataclasses import dataclass

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler


@dataclass
class ConsistencyReport:
    outliers: list[str]
    clusters: list[list[str]] | None
    needs_decision: bool
    table_md: str


def _features(m):
    shot = float(np.median([s.end - s.start for s in m.shots])) if m.shots else np.nan
    graphic = float(m.text is not None)
    text_height = float(np.median(m.text.height)) if m.text and m.text.height else np.nan
    return np.asarray([shot, m.color.yavg, m.color.satavg, m.color.uavg, m.color.vavg,
                       m.audio.lufs, graphic, text_height], dtype=float)


def check(metrics: dict[str, object]) -> ConsistencyReport:
    names = list(metrics)
    if not names:
        return ConsistencyReport([], None, False, "| Mẫu | Trạng thái |\n|---|---|\n")
    matrix = np.vstack([_features(metrics[name]) for name in names])
    # Impute missing values with that feature's median; all-missing columns are omitted.
    keep = ~np.all(np.isnan(matrix), axis=0)
    matrix = matrix[:, keep]
    if matrix.shape[1]:
        medians = np.nanmedian(matrix, axis=0)
        rows, cols = np.where(np.isnan(matrix))
        matrix[rows, cols] = medians[cols]
    med = np.median(matrix, axis=0) if matrix.shape[1] else np.array([])
    mad = np.median(np.abs(matrix - med), axis=0) if matrix.shape[1] else np.array([])
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.abs(matrix - med) / (1.4826 * mad)
    z[:, mad == 0] = np.where(np.abs(matrix[:, mad == 0] - med[mad == 0]) > 1e-12, np.inf, 0)
    outlier_indices = np.where(np.sum(z > 2.5, axis=1) >= 2)[0]
    outliers = [names[i] for i in outlier_indices]
    clusters = None
    if len(names) >= 4 and matrix.shape[1] and len(np.unique(matrix, axis=0)) >= 2:
        scaled = StandardScaler().fit_transform(matrix)
        candidates = []
        distinct = len(np.unique(scaled, axis=0))
        for k in (2, 3):
            if len(names) < k * 2 or distinct < k:
                continue
            labels = KMeans(n_clusters=k, random_state=0, n_init=10).fit_predict(scaled)
            counts = np.bincount(labels, minlength=k)
            if min(counts) < 2:
                continue
            score = float(silhouette_score(scaled, labels))
            if score >= 0.5:
                groups = [[names[i] for i in range(len(names)) if labels[i] == group] for group in range(k)]
                candidates.append((score, groups))
        if candidates:
            clusters = max(candidates, key=lambda candidate: candidate[0])[1]
    status = {name: ("ngoại lai" if name in outliers else "") for name in names}
    lines = ["| Mẫu | Trạng thái |", "|---|---|"]
    lines.extend(f"| {name} | {status[name]} |" for name in names)
    if clusters:
        lines += ["", f"{len(clusters)} nhóm phong cách có thể có:"]
        lines += [f"- Nhóm {i + 1}: {', '.join(group)}" for i, group in enumerate(clusters)]
    return ConsistencyReport(outliers, clusters, bool(outliers or clusters), "\n".join(lines) + "\n")
