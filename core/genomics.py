"""Genomic Lab core for CELLNEXUS.

Single-cell RNA-seq analysis built only on numpy, pandas, scipy and
matplotlib.  Optional libraries -- scanpy, anndata, scikit-learn,
leidenalg and umap-learn -- are imported behind guards and are never
required: every step has a pure numpy/pandas fallback, and a missing
optional library produces a clear message instead of breaking the
other modules.

Scientific safeguards (enforced by design, not just documentation)
------------------------------------------------------------------
* Clusters are exploratory groupings of cells with similar expression.
  They are NEVER presented as validated cell types.
* Marker genes are computed honestly from the supplied data; no gene
  is invented and no biological interpretation is attached to a list.
* The original input is kept separate from processed data: every
  transform returns a new DataFrame and never mutates its input.
* Normalisation (total-count scaling + log1p) changes the scale of
  the data; batch effects are not removed by this pipeline and must
  be checked separately before biological conclusions are drawn.
* If a step cannot run (missing dependency, invalid input) it raises
  a clear error instead of fabricating a result.
"""

from __future__ import annotations

import gzip
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

try:  # optional: only needed for .h5ad files
    import anndata  # type: ignore
except Exception:  # pragma: no cover - environment dependent
    anndata = None

try:  # optional: only needed for sklearn clustering
    from sklearn.cluster import KMeans as _SklearnKMeans  # type: ignore
except Exception:  # pragma: no cover
    _SklearnKMeans = None

try:  # optional: only needed for UMAP
    import umap as _umap  # type: ignore
except Exception:  # pragma: no cover
    _umap = None

try:
    from scipy import io as _scipy_io
    from scipy import stats as _scipy_stats
    from scipy.spatial import cKDTree as _cKDTree
except Exception:  # pragma: no cover
    _scipy_io = None
    _scipy_stats = None
    _cKDTree = None

try:
    import matplotlib

    matplotlib.use("Agg")
except Exception:  # pragma: no cover
    pass
from matplotlib.figure import Figure

__all__ = [
    "load_expression_csv",
    "load_h5ad",
    "load_10x",
    "compute_qc",
    "compute_gene_qc",
    "filter_cells",
    "normalize_total",
    "log1p_transform",
    "select_highly_variable_genes",
    "scale_data",
    "run_pca",
    "nearest_neighbours",
    "cluster_cells",
    "run_umap",
    "marker_genes",
    "differential_expression",
    "plot_qc",
    "plot_pca",
    "plot_umap",
    "plot_cluster_counts",
]

_MITO_PREFIXES = ("MT-", "mt-")


# ----------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------
def _make_unique(columns) -> list:
    """Make column labels unique by appending _1, _2, ... as needed."""
    seen: dict = {}
    out = []
    for name in columns:
        name = str(name)
        if name in seen:
            seen[name] += 1
            out.append(f"{name}_{seen[name]}")
        else:
            seen[name] = 0
            out.append(name)
    return out


def _validate_expression(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Validate an expression matrix (rows=cells, cols=genes)."""
    if df is None or df.empty or df.shape[0] == 0 or df.shape[1] == 0:
        raise ValueError(
            f"{source}: expression matrix is empty -- expected rows=cells "
            "and columns=genes with at least one cell and one gene."
        )
    # Coerce to numeric; report columns that cannot be converted.
    bad = []
    numeric = pd.DataFrame(index=df.index)
    for col in df.columns:
        converted = pd.to_numeric(df[col], errors="coerce")
        if converted.isna().all():
            bad.append(str(col))
        numeric[col] = converted
    if bad:
        raise ValueError(
            f"{source}: the following columns are not numeric expression "
            f"values and cannot be analysed: {', '.join(bad[:10])}"
            + (" ..." if len(bad) > 10 else "")
            + ". Remove non-numeric columns or check the file format."
        )
    if numeric.isna().all().all():
        raise ValueError(f"{source}: all expression values are missing (NaN).")
    # A gene that is entirely missing carries no information; drop it
    # rather than letting NaNs propagate through every downstream step.
    numeric = numeric.dropna(axis=1, how="all")
    if numeric.shape[1] == 0:
        raise ValueError(f"{source}: no usable (non-missing) gene columns remain.")
    numeric = numeric.fillna(0.0)
    if (numeric.values < 0).any():
        raise ValueError(
            f"{source}: expression counts must not be negative. "
            "Check that the file contains raw or normalised counts, not "
            "already-centred / scaled values."
        )
    return numeric.astype(float)


def load_expression_csv(path) -> pd.DataFrame:
    """Load a CSV expression matrix: rows=cells, columns=genes.

    The first column is treated as the cell identifier when it is
    named ``cell_id`` / ``cell`` / ``barcode`` / ``index`` (or is
    unnamed) or when it contains non-numeric, unique identifiers.
    Otherwise all columns are treated as genes and cells get a
    default integer index.  Raises ValueError with a clear message
    for empty, non-numeric or all-NaN input.
    """
    path = Path(path)
    if not path.exists():
        raise ValueError(f"CSV file not found: {path}")
    try:
        raw = pd.read_csv(path)
    except Exception as exc:  # unreadable / malformed CSV
        raise ValueError(f"Could not read CSV file {path}: {exc}") from exc
    if raw.empty or raw.shape[1] == 0:
        raise ValueError(f"CSV file is empty: {path}")

    first = raw.columns[0]
    first_name = str(first).strip().lower()
    first_is_id_name = first_name in {
        "cell_id", "cellid", "cell", "barcode", "barcodes",
        "index", "unnamed: 0", "cell_name", "sample",
    }
    first_is_text = raw.iloc[:, 0].dtype == object or first_is_id_name
    first_unique = raw.iloc[:, 0].nunique(dropna=False) == len(raw)

    if first_is_id_name or (first_is_text and first_unique):
        df = raw.set_index(raw.columns[0])
        df.index.name = "cell_id"
    else:
        df = raw.copy()
        df.index.name = "cell_id"

    df.columns = _make_unique(df.columns)
    df.index = df.index.astype(str)
    if df.index.duplicated().any():
        raise ValueError(
            f"CSV file {path}: cell identifiers in the first column are "
            "duplicated. Each row must be a different cell."
        )
    return _validate_expression(df, f"CSV file {path}")


def load_h5ad(path) -> pd.DataFrame:
    """Load a .h5ad file via anndata, if anndata is installed.

    Raises RuntimeError with an installation message when anndata is
    missing, so the caller can show it instead of crashing.
    """
    path = Path(path)
    if not path.exists():
        raise ValueError(f".h5ad file not found: {path}")
    if anndata is None:
        raise RuntimeError(
            ".h5ad support needs the optional 'anndata' package "
            "(and 'scanpy' for the full Scanpy workflow). Install it with:\n"
            "    pip install anndata scanpy\n"
            "CSV expression matrices can be analysed without it."
        )
    try:
        adata = anndata.read_h5ad(str(path))
    except Exception as exc:
        raise ValueError(f"Could not read .h5ad file {path}: {exc}") from exc
    x = adata.X
    if hasattr(x, "toarray"):  # sparse matrix
        x = x.toarray()
    x = np.asarray(x, dtype=float)
    genes = _make_unique(list(adata.var_names.astype(str)))
    cells = list(adata.obs_names.astype(str))
    df = pd.DataFrame(x, index=cells, columns=genes)
    df.index.name = "cell_id"
    return _validate_expression(df, f".h5ad file {path}")


def _read_text_lines(path: Path) -> list:
    if str(path).endswith(".gz"):
        with gzip.open(path, "rt") as fh:
            return fh.read().splitlines()
    return path.read_text(errors="replace").splitlines()


def load_10x(matrix_dir) -> pd.DataFrame:
    """Load a 10x Genomics matrix directory.

    Expects ``matrix.mtx[.gz]``, ``genes.tsv[.gz]`` or
    ``features.tsv[.gz]``, and ``barcodes.tsv[.gz]`` in the directory.
    The MTX file is genes x cells and is transposed to cells x genes.
    Raises an informative error naming the missing files.
    """
    directory = Path(matrix_dir)
    if not directory.is_dir():
        raise ValueError(f"10x directory not found: {directory}")

    def _find(*names):
        for name in names:
            candidate = directory / name
            if candidate.exists():
                return candidate
        return None

    mtx = _find("matrix.mtx", "matrix.mtx.gz")
    genes_file = _find("features.tsv", "features.tsv.gz", "genes.tsv", "genes.tsv.gz")
    barcodes_file = _find("barcodes.tsv", "barcodes.tsv.gz")
    missing = [
        label for label, found in
        (("matrix.mtx[.gz]", mtx), ("features.tsv[.gz] or genes.tsv[.gz]", genes_file),
         ("barcodes.tsv[.gz]", barcodes_file))
        if found is None
    ]
    if missing:
        present = sorted(p.name for p in directory.iterdir())
        raise ValueError(
            f"10x directory {directory} is missing: {', '.join(missing)}. "
            f"Files found: {', '.join(present) if present else '(none)'}."
        )
    if _scipy_io is None:
        raise RuntimeError(
            "Loading 10x MTX files needs SciPy (scipy.io.mmread). "
            "Install it with: pip install scipy"
        )
    try:
        matrix = _scipy_io.mmread(str(mtx))
    except Exception as exc:
        raise ValueError(f"Could not read 10x matrix {mtx}: {exc}") from exc
    if hasattr(matrix, "toarray"):
        matrix = matrix.toarray()
    matrix = np.asarray(matrix, dtype=float)

    gene_lines = [ln for ln in _read_text_lines(genes_file) if ln.strip()]
    genes = []
    for line in gene_lines:
        parts = line.rstrip("\n").split("\t")
        # features.tsv: id, gene symbol, type; genes.tsv: id, symbol
        genes.append(parts[1] if len(parts) > 1 else parts[0])
    barcodes = [ln.split("\t")[0] for ln in _read_text_lines(barcodes_file)
                if ln.strip()]
    if matrix.shape != (len(genes), len(barcodes)):
        raise ValueError(
            f"10x matrix shape {matrix.shape} does not match "
            f"{len(genes)} genes x {len(barcodes)} barcodes in {directory}."
        )
    df = pd.DataFrame(
        matrix.T, index=barcodes, columns=_make_unique(genes),
    )
    df.index.name = "cell_id"
    return _validate_expression(df, f"10x directory {directory}")


# ----------------------------------------------------------------------
# Quality control
# ----------------------------------------------------------------------
def _mito_columns(df: pd.DataFrame) -> list:
    return [c for c in df.columns
            if str(c).upper().startswith("MT-")]


def _numeric_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Return the numeric gene columns of *df*, dropping an id column.

    A DataFrame built directly from a CSV often still carries a
    ``cell_id`` text column; that column is an identifier, not a gene,
    and must not be coerced to float. Non-numeric columns are dropped
    here (loaders already reject them with a clear error).
    """
    numeric_cols = [
        c for c in df.columns
        if str(c).lower() not in ("cell_id", "cell", "barcode")
        and pd.api.types.is_numeric_dtype(df[c])
    ]
    if not numeric_cols:
        raise ValueError(
            "compute_qc: no numeric gene columns found — expected "
            "rows=cells and columns=genes with numeric counts."
        )
    return df[numeric_cols]


def compute_qc(df: pd.DataFrame) -> pd.DataFrame:
    """Per-cell QC metrics.

    Returns a DataFrame indexed like ``df`` with columns:
    ``total_counts`` (sum of counts in the cell), ``n_genes``
    (number of genes with count > 0) and ``pct_mito`` (percentage of
    counts from mitochondrial genes -- genes starting ``MT-`` / ``mt-``;
    0.0 when the matrix contains no such genes).
    """
    if df is None or df.empty:
        raise ValueError("compute_qc: expression matrix is empty.")
    df = _numeric_matrix(df)
    values = df.to_numpy(dtype=float)
    total = values.sum(axis=1)
    n_genes = (values > 0).sum(axis=1)
    mito = _mito_columns(df)
    if mito:
        mito_counts = df[mito].to_numpy(dtype=float).sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            pct_mito = np.where(total > 0, 100.0 * mito_counts / total, 0.0)
    else:
        pct_mito = np.zeros(len(df), dtype=float)
    return pd.DataFrame(
        {"total_counts": total, "n_genes": n_genes, "pct_mito": pct_mito},
        index=df.index,
    )


def compute_gene_qc(df: pd.DataFrame) -> pd.DataFrame:
    """Per-gene QC metrics: cells detected, mean and total counts."""
    if df is None or df.empty:
        raise ValueError("compute_gene_qc: expression matrix is empty.")
    df = _numeric_matrix(df)
    values = df.to_numpy(dtype=float)
    return pd.DataFrame(
        {
            "n_cells_detected": (values > 0).sum(axis=0),
            "mean_counts": values.mean(axis=0),
            "total_counts": values.sum(axis=0),
        },
        index=df.columns,
    )


def filter_cells(qc_df, min_counts=0, max_counts=np.inf, min_genes=0,
                 max_mito=100, expression_df=None):
    """Filter cells by QC thresholds.

    Returns ``(mask, filtered_df)`` where ``mask`` is a boolean Series
    aligned with ``qc_df`` and ``filtered_df`` is the filtered
    expression matrix when ``expression_df`` is supplied, otherwise
    the filtered QC table.  A cell passes when
    ``min_counts <= total_counts <= max_counts``,
    ``n_genes >= min_genes`` and ``pct_mito <= max_mito``.
    """
    if qc_df is None or qc_df.empty:
        raise ValueError("filter_cells: QC table is empty.")
    for col in ("total_counts", "n_genes", "pct_mito"):
        if col not in qc_df.columns:
            raise ValueError(f"filter_cells: QC table is missing column '{col}'.")
    if min_counts < 0 or min_genes < 0 or max_mito < 0 or max_mito > 100:
        raise ValueError(
            "filter_cells: thresholds must satisfy min_counts >= 0, "
            "min_genes >= 0 and 0 <= max_mito <= 100."
        )
    if max_counts < min_counts:
        raise ValueError("filter_cells: max_counts must be >= min_counts.")
    mask = (
        (qc_df["total_counts"] >= min_counts)
        & (qc_df["total_counts"] <= max_counts)
        & (qc_df["n_genes"] >= min_genes)
        & (qc_df["pct_mito"] <= max_mito)
    )
    if expression_df is not None:
        if not expression_df.index.equals(qc_df.index):
            raise ValueError(
                "filter_cells: expression matrix index does not match the "
                "QC table index -- filter the same cells in the same order."
            )
        return mask, expression_df.loc[mask]
    return mask, qc_df.loc[mask]


# ----------------------------------------------------------------------
# Normalisation / transformation
# ----------------------------------------------------------------------
def normalize_total(df: pd.DataFrame, target: float = 10000) -> pd.DataFrame:
    """Scale each cell's counts to ``target`` total counts.

    Cells with zero total counts stay at zero.  Normalisation makes
    cells comparable despite different sequencing depths; it does not
    remove batch effects.
    """
    if df is None or df.empty:
        raise ValueError("normalize_total: expression matrix is empty.")
    if target <= 0:
        raise ValueError("normalize_total: target must be > 0.")
    totals = df.to_numpy(dtype=float).sum(axis=1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        scaled = np.where(totals > 0, df.to_numpy(dtype=float) / totals * target, 0.0)
    return pd.DataFrame(scaled, index=df.index, columns=df.columns)


def log1p_transform(df: pd.DataFrame) -> pd.DataFrame:
    """Natural-log transform: log(1 + x). Returns a new DataFrame."""
    if df is None or df.empty:
        raise ValueError("log1p_transform: expression matrix is empty.")
    return pd.DataFrame(
        np.log1p(df.to_numpy(dtype=float)), index=df.index, columns=df.columns,
    )


def select_highly_variable_genes(df, n_top: int = 2000) -> list:
    """Select highly variable genes by dispersion (variance / mean).

    Computed on log-transformed data (as supplied): for each gene,
    dispersion = variance / mean, with mean clipped away from zero.
    Returns the top ``n_top`` gene names sorted by dispersion,
    highest first (fewer if the matrix has fewer genes).
    """
    if df is None or df.empty:
        raise ValueError("select_highly_variable_genes: expression matrix is empty.")
    if n_top <= 0:
        raise ValueError("select_highly_variable_genes: n_top must be > 0.")
    values = df.to_numpy(dtype=float)
    means = values.mean(axis=0)
    variances = values.var(axis=0, ddof=1) if len(df) > 1 else np.zeros(len(means))
    safe_mean = np.clip(means, 1e-8, None)
    dispersion = variances / safe_mean
    dispersion = np.where(np.isfinite(dispersion), dispersion, 0.0)
    order = np.argsort(-dispersion, kind="stable")
    return [str(df.columns[i]) for i in order[: min(n_top, len(order))]]


def scale_data(df: pd.DataFrame) -> pd.DataFrame:
    """Z-score each gene (column) to mean 0 / SD 1, clipped to [-10, 10].

    Genes with zero variance become all zeros.
    """
    if df is None or df.empty:
        raise ValueError("scale_data: expression matrix is empty.")
    values = df.to_numpy(dtype=float)
    means = values.mean(axis=0)
    stds = values.std(axis=0, ddof=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        scaled = np.where(stds > 0, (values - means) / np.where(stds > 0, stds, 1.0), 0.0)
    scaled = np.clip(scaled, -10, 10)
    return pd.DataFrame(scaled, index=df.index, columns=df.columns)


# ----------------------------------------------------------------------
# Dimensionality reduction and clustering
# ----------------------------------------------------------------------
def run_pca(df_scaled: pd.DataFrame, n_components: int = 10):
    """PCA by SVD of the (already centred/scaled) matrix.

    Returns ``(scores, explained_variance_ratio, components)``:
    scores is a DataFrame with columns PC1..PCn, explained variance
    ratios sum to <= 1, components has shape (n_components, n_genes).
    """
    if df_scaled is None or df_scaled.empty:
        raise ValueError("run_pca: scaled matrix is empty.")
    if n_components <= 0:
        raise ValueError("run_pca: n_components must be > 0.")
    values = df_scaled.to_numpy(dtype=float)
    n_cells = values.shape[0]
    n_components = min(n_components, n_cells, values.shape[1])
    if n_components <= 0:
        raise ValueError("run_pca: not enough cells/genes for PCA.")
    centred = values - values.mean(axis=0, keepdims=True)
    # SVD: X = U S Vt
    _, singular, vt = np.linalg.svd(centred, full_matrices=False)
    scores_values = np.dot(centred, vt[:n_components].T)
    eigenvalues = (singular ** 2) / max(n_cells - 1, 1)
    total_variance = eigenvalues.sum()
    evr = eigenvalues[:n_components] / total_variance if total_variance > 0 \
        else np.zeros(n_components)
    scores = pd.DataFrame(
        scores_values,
        index=df_scaled.index,
        columns=[f"PC{i + 1}" for i in range(n_components)],
    )
    return scores, np.asarray(evr, dtype=float), np.asarray(vt[:n_components])


def nearest_neighbours(pca_scores, n_neighbors: int = 15):
    """Nearest neighbours of each cell in PCA space (excluding itself).

    Returns ``(indices, distances)`` arrays of shape
    (n_cells, n_neighbors). Uses a KD-tree when SciPy is available,
    otherwise brute-force Euclidean distances.
    """
    if isinstance(pca_scores, pd.DataFrame):
        values = pca_scores.to_numpy(dtype=float)
    else:
        values = np.asarray(pca_scores, dtype=float)
    n = values.shape[0]
    if n < 2:
        raise ValueError("nearest_neighbours: need at least 2 cells.")
    if n_neighbors <= 0:
        raise ValueError("nearest_neighbours: n_neighbors must be > 0.")
    k = min(n_neighbors, n - 1)
    if _cKDTree is not None:
        tree = _cKDTree(values)
        distances, indices = tree.query(values, k=k + 1)
        return np.asarray(indices[:, 1:]), np.asarray(distances[:, 1:])
    diff = values[:, None, :] - values[None, :, :]
    dist = np.sqrt((diff ** 2).sum(axis=2))
    np.fill_diagonal(dist, np.inf)
    indices = np.argsort(dist, axis=1)[:, :k]
    distances = np.take_along_axis(dist, indices, axis=1)
    return indices, distances


def _kmeans_numpy(values: np.ndarray, n_clusters: int, random_state: int = 0,
                  max_iter: int = 100) -> np.ndarray:
    """Deterministic k-means (numpy only). Fixed seed -> reproducible."""
    rng = np.random.RandomState(random_state)
    n = values.shape[0]
    if n_clusters > n:
        raise ValueError(
            f"cluster_cells: n_clusters ({n_clusters}) exceeds the number "
            f"of cells ({n})."
        )
    # Deterministic initialisation: spread seeds over the shuffled order.
    order = rng.permutation(n)
    centres = values[order[:n_clusters]].astype(float).copy()
    labels = np.zeros(n, dtype=int)
    for _ in range(max_iter):
        diff = values[:, None, :] - centres[None, :, :]
        dist = (diff ** 2).sum(axis=2)
        new_labels = dist.argmin(axis=1)
        if np.array_equal(new_labels, labels):
            labels = new_labels
            break
        labels = new_labels
        for j in range(n_clusters):
            members = values[labels == j]
            if len(members):
                centres[j] = members.mean(axis=0)
            else:  # empty cluster: re-seed at the farthest cell
                farthest = np.argmax(dist.min(axis=1))
                centres[j] = values[farthest]
    return labels


def cluster_cells(pca_scores, n_clusters: int = 5, random_state: int = 0):
    """Cluster cells in PCA space.

    Uses scikit-learn KMeans when available, otherwise the deterministic
    numpy k-means above (max 100 iterations). Returns an integer
    label array aligned with ``pca_scores`` rows.

    The result is an exploratory grouping only -- clusters are NOT
    cell types and must be validated against independent markers
    before any biological label is attached.
    """
    if isinstance(pca_scores, pd.DataFrame):
        values = pca_scores.to_numpy(dtype=float)
    else:
        values = np.asarray(pca_scores, dtype=float)
    if values.shape[0] < 2:
        raise ValueError("cluster_cells: need at least 2 cells.")
    if n_clusters <= 0:
        raise ValueError("cluster_cells: n_clusters must be > 0.")
    if n_clusters > values.shape[0]:
        raise ValueError(
            f"cluster_cells: n_clusters ({n_clusters}) exceeds the number "
            f"of cells ({values.shape[0]})."
        )
    if _SklearnKMeans is not None:
        model = _SklearnKMeans(
            n_clusters=n_clusters, random_state=random_state, n_init=10,
        )
        return np.asarray(model.fit_predict(values), dtype=int)
    return _kmeans_numpy(values, n_clusters, random_state=random_state)


def run_umap(pca_scores, n_components: int = 2):
    """UMAP embedding of PCA scores, with a PCA fallback.

    Returns ``(embedding, used_umap)`` where embedding is an
    (n_cells, n_components) array. When umap-learn is not installed,
    ``used_umap`` is False and the embedding is simply the first
    ``n_components`` principal components -- labelled as such by the
    caller, never presented as a UMAP.
    """
    if isinstance(pca_scores, pd.DataFrame):
        values = pca_scores.to_numpy(dtype=float)
    else:
        values = np.asarray(pca_scores, dtype=float)
    if values.shape[0] < 3:
        raise ValueError("run_umap: need at least 3 cells.")
    if n_components <= 0:
        raise ValueError("run_umap: n_components must be > 0.")
    if _umap is not None:
        try:
            reducer = _umap.UMAP(n_components=n_components, random_state=0)
            return np.asarray(reducer.fit_transform(values), dtype=float), True
        except Exception:
            pass  # fall through to the PCA fallback below
    n = min(n_components, values.shape[1])
    embedding = np.zeros((values.shape[0], n_components), dtype=float)
    embedding[:, :n] = values[:, :n]
    return embedding, False


# ----------------------------------------------------------------------
# Markers and differential expression
# ----------------------------------------------------------------------
def _log2fc(mean_in: float, mean_other: float) -> float:
    """log2 fold-change from a difference of log1p means.

    (mean_in - mean_other) is a difference of natural-log counts, so
    dividing by ln(2) converts it to a log2 fold-change.
    """
    return float((mean_in - mean_other) / math.log(2.0))


def marker_genes(df_log, labels, n_top: int = 5):
    """Top marker genes per cluster, computed from the data.

    Returns ``{cluster_label: [(gene, mean_in_cluster, mean_other,
    log2fc), ...]}`` sorted by log2fc, highest first.  Genes are
    ranked only by the observed expression difference; no gene is
    invented and no cell-type name is attached.
    """
    if df_log is None or df_log.empty:
        raise ValueError("marker_genes: log-transformed matrix is empty.")
    labels = np.asarray(labels)
    if len(labels) != len(df_log):
        raise ValueError(
            f"marker_genes: {len(labels)} labels for {len(df_log)} cells."
        )
    if n_top <= 0:
        raise ValueError("marker_genes: n_top must be > 0.")
    values = df_log.to_numpy(dtype=float)
    result = {}
    for cluster in sorted(set(labels.tolist())):
        in_mask = labels == cluster
        if in_mask.sum() == 0 or (~in_mask).sum() == 0:
            continue
        mean_in = values[in_mask].mean(axis=0)
        mean_other = values[~in_mask].mean(axis=0)
        log2fc = (mean_in - mean_other) / math.log(2.0)
        order = np.argsort(-log2fc, kind="stable")[:n_top]
        result[cluster] = [
            (str(df_log.columns[i]), float(mean_in[i]),
             float(mean_other[i]), float(log2fc[i]))
            for i in order
        ]
    return result


def differential_expression(df_log, labels, group_a, group_b) -> pd.DataFrame:
    """Differential expression between two label groups.

    Returns a DataFrame with columns gene, mean_a, mean_b, log2fc and
    p_value (Welch's t-test via SciPy when available, otherwise NaN),
    sorted by log2fc descending.  No multiple-testing correction is
    applied -- p-values are exploratory and must be interpreted with
    that caveat.
    """
    if df_log is None or df_log.empty:
        raise ValueError("differential_expression: log-transformed matrix is empty.")
    labels = np.asarray(labels)
    if len(labels) != len(df_log):
        raise ValueError(
            "differential_expression: label count does not match cell count."
        )
    mask_a = labels == group_a
    mask_b = labels == group_b
    if mask_a.sum() < 2 or mask_b.sum() < 2:
        raise ValueError(
            "differential_expression: each group needs at least 2 cells "
            f"(group {group_a!r}: {int(mask_a.sum())}, "
            f"group {group_b!r}: {int(mask_b.sum())})."
        )
    values = df_log.to_numpy(dtype=float)
    mean_a = values[mask_a].mean(axis=0)
    mean_b = values[mask_b].mean(axis=0)
    log2fc = (mean_a - mean_b) / math.log(2.0)
    p_values = np.full(values.shape[1], np.nan)
    if _scipy_stats is not None:
        for i in range(values.shape[1]):
            try:
                _, p = _scipy_stats.ttest_ind(
                    values[mask_a, i], values[mask_b, i], equal_var=False,
                )
                p_values[i] = float(p)
            except Exception:
                p_values[i] = np.nan
    out = pd.DataFrame(
        {
            "gene": [str(c) for c in df_log.columns],
            "mean_a": mean_a,
            "mean_b": mean_b,
            "log2fc": log2fc,
            "p_value": p_values,
        }
    )
    return out.sort_values("log2fc", ascending=False).reset_index(drop=True)


# ----------------------------------------------------------------------
# Plots (each returns a matplotlib Figure)
# ----------------------------------------------------------------------
def _new_figure(nrows=1, ncols=1, figsize=(7, 4.5)):
    fig = Figure(figsize=figsize)
    axes = fig.subplots(nrows, ncols)
    return fig, axes


def plot_qc(qc_df: pd.DataFrame) -> Figure:
    """QC figure: histograms of total counts / genes / % mito and a
    total-counts vs n_genes scatter coloured by % mito."""
    if qc_df is None or qc_df.empty:
        raise ValueError("plot_qc: QC table is empty.")
    fig, axes = _new_figure(2, 2, figsize=(8, 6))
    ax_t, ax_g, ax_m, ax_s = axes.flat
    ax_t.hist(qc_df["total_counts"], bins=20, color="#2c7fb8")
    ax_t.set_title("Total counts per cell")
    ax_t.set_xlabel("Total counts")
    ax_t.set_ylabel("Cells")
    ax_g.hist(qc_df["n_genes"], bins=20, color="#41b6c4")
    ax_g.set_title("Detected genes per cell")
    ax_g.set_xlabel("Genes detected (count > 0)")
    ax_g.set_ylabel("Cells")
    ax_m.hist(qc_df["pct_mito"], bins=20, color="#e67e22")
    ax_m.set_title("Mitochondrial % per cell")
    ax_m.set_xlabel("% mito counts")
    ax_m.set_ylabel("Cells")
    sc = ax_s.scatter(
        qc_df["total_counts"], qc_df["n_genes"],
        c=qc_df["pct_mito"], cmap="viridis", s=18, alpha=0.8,
    )
    ax_s.set_title("Total counts vs detected genes")
    ax_s.set_xlabel("Total counts")
    ax_s.set_ylabel("Genes detected")
    fig.colorbar(sc, ax=ax_s, label="% mito")
    fig.tight_layout()
    return fig


def _scatter_with_labels(ax, x, y, labels, title, xlabel, ylabel):
    if labels is None:
        ax.scatter(x, y, s=18, alpha=0.8, color="#2c7fb8")
    else:
        labels = np.asarray(labels)
        for lab in sorted(set(labels.tolist())):
            mask = labels == lab
            ax.scatter(x[mask], y[mask], s=18, alpha=0.8, label=f"Cluster {lab}")
        ax.legend(markerscale=1.5, fontsize="small")
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)


def plot_pca(scores, labels=None) -> Figure:
    """PCA scatter (PC1 vs PC2), coloured by cluster label if given."""
    if isinstance(scores, pd.DataFrame):
        values = scores.to_numpy(dtype=float)
        xlab = str(scores.columns[0]) if scores.shape[1] > 0 else "PC1"
        ylab = str(scores.columns[1]) if scores.shape[1] > 1 else "PC2"
    else:
        values = np.asarray(scores, dtype=float)
        xlab, ylab = "PC1", "PC2"
    if values.shape[0] == 0 or values.shape[1] < 2:
        raise ValueError("plot_pca: need at least 2 principal components.")
    fig, ax = _new_figure(1, 1, figsize=(6.5, 5))
    _scatter_with_labels(ax, values[:, 0], values[:, 1], labels,
                         "PCA (PC1 vs PC2)", xlab, ylab)
    fig.tight_layout()
    return fig


def plot_umap(embedding, labels=None, used_umap: bool = True) -> Figure:
    """UMAP (or PCA-fallback) scatter, coloured by cluster label."""
    emb = np.asarray(embedding, dtype=float)
    if emb.shape[0] == 0 or emb.shape[1] < 2:
        raise ValueError("plot_umap: embedding needs at least 2 dimensions.")
    title = "UMAP" if used_umap else "UMAP unavailable -- PCA PC1 vs PC2 shown"
    fig, ax = _new_figure(1, 1, figsize=(6.5, 5))
    _scatter_with_labels(ax, emb[:, 0], emb[:, 1], labels,
                         title, "Dimension 1", "Dimension 2")
    fig.tight_layout()
    return fig


def plot_cluster_counts(labels) -> Figure:
    """Bar chart of cell counts per cluster."""
    labels = np.asarray(labels)
    if len(labels) == 0:
        raise ValueError("plot_cluster_counts: no labels given.")
    uniq, counts = np.unique(labels, return_counts=True)
    fig, ax = _new_figure(1, 1, figsize=(6.5, 4))
    ax.bar([str(u) for u in uniq], counts, color="#2c7fb8")
    ax.set_title("Cells per cluster (exploratory groups, not cell types)")
    ax.set_xlabel("Cluster")
    ax.set_ylabel("Cells")
    for i, count in enumerate(counts):
        ax.text(i, count, str(count), ha="center", va="bottom")
    fig.tight_layout()
    return fig
