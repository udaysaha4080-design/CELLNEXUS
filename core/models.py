"""Mathematical models for CELLNEXUS — Mathematical Lab core.

Only numpy, pandas, scipy and matplotlib are used here; this module has
no GUI dependency so it can be imported and tested headlessly.

Models
------
Exponential growth:  dN/dt = rN            ->  N(t) = N0 * exp(r t)
Logistic growth:     dN/dt = rN (1 - N/K)  ->  N(t) = K / (1 + ((K-N0)/N0) exp(-r t))

Assumptions and limitations
---------------------------
* A curve fit does **not** prove a biological mechanism. Exponential and
  logistic curves can both describe many unrelated processes; a good fit
  is evidence of consistency with a model, not of the mechanism that
  produced the data.
* Identifiability: the logistic carrying capacity ``K`` is only
  identifiable when the data actually approach the plateau. If growth is
  still in its (near-)exponential phase, ``K`` and ``r`` trade off
  against each other, the fit is ill-conditioned and the covariance
  (hence the reported standard errors) will be large. Do not report a
  precise ``K`` from data that never slow down.
* Uncertainty: standard errors are derived from the covariance matrix
  returned by ``scipy.optimize.curve_fit`` (the inverse of the
  approximate Hessian at the optimum, assuming independent,
  homoscedastic, normally distributed residuals). If residuals are
  heteroscedastic, correlated, or the model is misspecified, those
  standard errors understate the real uncertainty. Always inspect the
  residual plot.
* Counts are treated as continuous, positive quantities. The models do
  not account for lag phase, cell death, nutrient depletion dynamics,
  spatial effects, measurement error structure, or batch effects.
* Pixel / time units are whatever the input data use. No unit conversion
  is performed; do not report micrometres or other physical units
  unless the input carries that calibration.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from scipy.optimize import curve_fit

__all__ = [
    "exponential_model",
    "logistic_model",
    "load_timeseries_csv",
    "generate_synthetic",
    "fit_exponential",
    "fit_logistic",
    "goodness_of_fit",
    "compare_models",
    "validate_fit_on_synthetic",
    "plot_fit",
    "plot_residuals",
]


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

def exponential_model(t, N0, r):
    """Exponential growth ``N(t) = N0 * exp(r * t)``.

    Parameters
    ----------
    t : array-like
        Time points.
    N0 : float
        Population at t = 0; must be > 0.
    r : float
        Growth rate (per unit time); must be > 0 for growth.
    """
    t = np.asarray(t, dtype=float)
    if N0 <= 0:
        raise ValueError("N0 must be > 0 for the exponential model.")
    # Clip the exponent to avoid overflow to inf for extreme inputs.
    return N0 * np.exp(np.clip(r * t, -700.0, 700.0))


def logistic_model(t, N0, r, K):
    """Logistic growth ``N(t) = K / (1 + ((K-N0)/N0) * exp(-r * t))``.

    Parameters
    ----------
    t : array-like
        Time points.
    N0 : float
        Population at t = 0; must satisfy 0 < N0 < K.
    r : float
        Growth rate (per unit time); must be > 0.
    K : float
        Carrying capacity; must satisfy K > N0.

    The closed form is only valid for 0 < N0 < K; other values raise
    ``ValueError`` instead of silently returning a nonsensical curve.
    """
    t = np.asarray(t, dtype=float)
    if N0 <= 0:
        raise ValueError("N0 must be > 0 for the logistic model.")
    if K <= N0:
        raise ValueError("K must be > N0 for the logistic model.")
    exponent = np.clip(-r * t, -700.0, 700.0)
    return K / (1.0 + ((K - N0) / N0) * np.exp(exponent))


# ---------------------------------------------------------------------------
# Input / validation helpers
# ---------------------------------------------------------------------------

_TIME_ALIASES = {
    "time": "time", "t": "time", "day": "time", "days": "time",
    "hour": "time", "hours": "time", "time_days": "time", "time_h": "time",
}
_COUNT_ALIASES = {
    "count": "count", "n": "count", "cells": "count",
    "cell_count": "count", "cell number": "count", "cell_number": "count",
    "population": "count", "n_cells": "count", "cellcount": "count",
}


def _validate_timeseries(df):
    """Validate an in-memory time-series DataFrame and return a clean copy.

    Raises ``ValueError`` if columns are missing, values are non-numeric
    or non-finite, counts are not positive, times are negative, times
    are not strictly increasing, or there are fewer than 3 rows.
    """
    if not isinstance(df, pd.DataFrame):
        raise ValueError("Input must be a pandas DataFrame with 'time' and 'count' columns.")
    if "time" not in df.columns or "count" not in df.columns:
        raise ValueError(
            f"DataFrame must contain 'time' and 'count' columns; got {list(df.columns)}."
        )
    out = df[["time", "count"]].copy()
    out["time"] = pd.to_numeric(out["time"], errors="coerce")
    out["count"] = pd.to_numeric(out["count"], errors="coerce")
    if out.isna().any().any():
        raise ValueError("time and count must be numeric (non-numeric values found).")
    out = out.astype(float).reset_index(drop=True)
    if len(out) < 3:
        raise ValueError("At least 3 time points are required to fit a growth model.")
    if not np.isfinite(out["time"].to_numpy()).all() or not np.isfinite(out["count"].to_numpy()).all():
        raise ValueError("time and count must be finite numbers.")
    if (out["time"] < 0).any():
        raise ValueError("time values must be >= 0.")
    if (out["count"] <= 0).any():
        raise ValueError("count values must be > 0.")
    if not out["time"].is_monotonic_increasing or out["time"].duplicated().any():
        raise ValueError("time values must be strictly increasing (sorted, no duplicates).")
    return out


def load_timeseries_csv(path):
    """Load a time-series CSV and return a DataFrame with ``time``/``count``.

    Accepted headers (case-insensitive, whitespace stripped)::

        time / count,  t / N,  day / cells

    plus the aliases in ``_TIME_ALIASES`` / ``_COUNT_ALIASES``.

    Raises
    ------
    ValueError
        If the required columns are missing or the values fail
        validation (non-numeric, non-positive counts, unsorted or
        duplicate times, fewer than 3 rows).
    FileNotFoundError
        If ``path`` does not exist.
    """
    try:
        raw = pd.read_csv(path)
    except FileNotFoundError:
        raise
    except Exception as exc:  # e.g. empty file, parse error
        raise ValueError(f"Could not read CSV file {path!r}: {exc}") from exc

    normalised = {str(c).strip().lower(): c for c in raw.columns}
    time_col = count_col = None
    for key, original in normalised.items():
        if key in _TIME_ALIASES and time_col is None:
            time_col = original
        elif key in _COUNT_ALIASES and count_col is None:
            count_col = original
    if time_col is None or count_col is None:
        raise ValueError(
            "CSV must contain a time column (time/t/day) and a count column "
            f"(count/N/cells); got columns {list(raw.columns)}."
        )
    df = pd.DataFrame({"time": raw[time_col], "count": raw[count_col]})
    return _validate_timeseries(df)


# ---------------------------------------------------------------------------
# Synthetic data
# ---------------------------------------------------------------------------

def generate_synthetic(model="exponential", N0=100, r=0.3, K=10000,
                       t_max=20, n=21, noise=0.05, seed=42):
    """Generate a clearly labelled synthetic growth time series.

    Parameters
    ----------
    model : 'exponential' or 'logistic'
    N0, r, K : float
        True parameters (K is only used for the logistic model).
    t_max : float
        Last time point; times are evenly spaced from 0 to ``t_max``.
    n : int
        Number of time points (>= 3).
    noise : float
        Relative (multiplicative) Gaussian noise level, e.g. 0.05 = 5%.
        ``noise=0`` gives the exact model curve.
    seed : int or None
        Random seed for reproducibility.

    Returns
    -------
    (df, true_params) : tuple[pd.DataFrame, dict]
        ``df`` has columns ``time`` and ``count`` and carries
        ``df.attrs["synthetic"] == True``,
        ``df.attrs["model"]`` and ``df.attrs["true_params"]``.
        ``true_params`` is ``{"N0": N0, "r": r}`` for exponential and
        ``{"N0": N0, "r": r, "K": K}`` for logistic.

    The returned data are synthetic and must never be described as
    experimental data.
    """
    model = str(model).lower()
    if model not in ("exponential", "logistic"):
        raise ValueError("model must be 'exponential' or 'logistic'.")
    if N0 <= 0:
        raise ValueError("N0 must be > 0.")
    if r <= 0:
        raise ValueError("r must be > 0.")
    if model == "logistic" and K <= N0:
        raise ValueError("K must be > N0 for the logistic model.")
    if t_max <= 0:
        raise ValueError("t_max must be > 0.")
    if n < 3:
        raise ValueError("n must be >= 3.")
    if noise < 0:
        raise ValueError("noise must be >= 0.")

    t = np.linspace(0.0, float(t_max), int(n))
    if model == "exponential":
        clean = exponential_model(t, N0, r)
        true_params = {"N0": float(N0), "r": float(r)}
    else:
        clean = logistic_model(t, N0, r, K)
        true_params = {"N0": float(N0), "r": float(r), "K": float(K)}

    rng = np.random.default_rng(seed)
    if noise > 0:
        observed = clean * (1.0 + rng.normal(0.0, float(noise), size=clean.shape))
        observed = np.clip(observed, a_min=1e-9, a_max=None)
    else:
        observed = clean.copy()

    df = pd.DataFrame({"time": t, "count": observed})
    df.attrs["synthetic"] = True
    df.attrs["source"] = "synthetic"
    df.attrs["model"] = model
    df.attrs["true_params"] = dict(true_params)
    return df, true_params


# ---------------------------------------------------------------------------
# Goodness of fit
# ---------------------------------------------------------------------------

def goodness_of_fit(y, ypred, n_params=2):
    """Goodness-of-fit statistics for observed ``y`` vs predicted ``ypred``.

    Returns ``{"r2", "rmse", "mae", "aic", "bic"}`` where AIC/BIC use
    ``n * log(RSS / n) + 2k`` / ``n * log(RSS / n) + k * log(n)``
    with ``k = n_params``. ``n_params`` defaults to 2 (exponential);
    callers fitting the logistic model must pass ``n_params=3``.
    """
    y = np.asarray(y, dtype=float)
    ypred = np.asarray(ypred, dtype=float)
    if y.shape != ypred.shape or y.size == 0:
        raise ValueError("y and ypred must be non-empty arrays of the same shape.")
    n = int(y.size)
    residuals = y - ypred
    rss = float(np.sum(residuals ** 2))
    tss = float(np.sum((y - np.mean(y)) ** 2))
    if tss == 0:
        r2 = 1.0 if rss == 0 else 0.0
    else:
        r2 = 1.0 - rss / tss
    rmse = float(np.sqrt(rss / n))
    mae = float(np.mean(np.abs(residuals)))
    # Floor RSS/n so a (near-)perfect fit gives a large negative but
    # finite AIC/BIC instead of -inf.
    rss_per_n = max(rss / n, 1e-300)
    k = int(n_params)
    aic = float(n * np.log(rss_per_n) + 2 * k)
    bic = float(n * np.log(rss_per_n) + k * np.log(n))
    return {"r2": float(r2), "rmse": rmse, "mae": mae, "aic": aic, "bic": bic}


# ---------------------------------------------------------------------------
# Fitting
# ---------------------------------------------------------------------------

def _initial_guess(df, model):
    """Data-driven starting values: log-linear slope for r, first count for N0."""
    t = df["time"].to_numpy(dtype=float)
    y = df["count"].to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        slope, intercept = np.polyfit(t, np.log(np.maximum(y, 1e-9)), 1)
    r0 = float(np.clip(slope, 0.01, 2.0)) if np.isfinite(slope) and slope > 0 else 0.2
    n0 = float(y[0]) if y[0] > 0 else float(np.exp(intercept)) if np.isfinite(intercept) else 100.0
    if model == "exponential":
        return [n0, r0]
    k0 = float(max(np.max(y) * 2.0, n0 * 1.5))
    return [n0, r0, k0]


def _fit(df, model, p0):
    df = _validate_timeseries(df)
    t = df["time"].to_numpy(dtype=float)
    y = df["count"].to_numpy(dtype=float)
    max_count = float(np.max(y))

    if model == "exponential":
        func, param_names = exponential_model, ["N0", "r"]
        lower = [1e-9, 1e-9]
        upper = [np.inf, np.inf]
        default_p0 = _initial_guess(df, model)
    else:
        func, param_names = logistic_model, ["N0", "r", "K"]
        # K must exceed the largest observed count: the population cannot
        # have a carrying capacity below a count already observed.
        lower = [1e-9, 1e-9, max_count]
        upper = [np.inf, np.inf, np.inf]
        default_p0 = _initial_guess(df, model)

    if p0 is None:
        p0_arr = np.asarray(default_p0, dtype=float)
    else:
        p0_arr = np.asarray(p0, dtype=float)
        if p0_arr.shape != (len(param_names),):
            raise ValueError(f"p0 must have {len(param_names)} values for the {model} model.")
        # Clip a user-supplied guess into the bounds instead of failing.
        p0_arr = np.array([
            min(max(v, lo + 1e-9 if np.isfinite(lo) else v), hi - 1e-9 if np.isfinite(hi) else v)
            if np.isfinite(hi) else max(v, lo + 1e-9)
            for v, lo, hi in zip(p0_arr, lower, upper)
        ], dtype=float)

    try:
        popt, pcov = curve_fit(
            func, t, y, p0=p0_arr, bounds=(lower, upper), maxfev=10000,
        )
    except Exception as exc:
        raise RuntimeError(f"{model} fit failed: {exc}") from exc

    predictions = func(t, *popt)
    residuals = y - predictions
    stats = goodness_of_fit(y, predictions, n_params=len(param_names))
    params = {name: float(value) for name, value in zip(param_names, popt)}
    return {
        "model": model,
        "params": params,
        "param_names": list(param_names),
        "param_values": np.asarray(popt, dtype=float),
        "covariance": np.asarray(pcov, dtype=float),
        "predictions": np.asarray(predictions, dtype=float),
        "residuals": np.asarray(residuals, dtype=float),
        "r2": stats["r2"],
        "rmse": stats["rmse"],
        "mae": stats["mae"],
        "aic": stats["aic"],
        "bic": stats["bic"],
        "n": int(len(df)),
    }


def fit_exponential(df, p0=None):
    """Fit the exponential model with ``scipy.optimize.curve_fit``.

    Bounds enforce N0 > 0 and r > 0. Raises ``RuntimeError`` (wrapping
    the scipy message) if the fit fails, and ``ValueError`` for invalid
    input data. See the module docstring: a good fit does not prove a
    mechanism, and standard errors come from the fit covariance.
    """
    return _fit(df, "exponential", p0)


def fit_logistic(df, p0=None):
    """Fit the logistic model with ``scipy.optimize.curve_fit``.

    Bounds enforce N0 > 0, r > 0 and K > max observed count. Raises
    ``RuntimeError`` (wrapping the scipy message) if the fit fails.
    If the data never approach a plateau, K is weakly identified — see
    the module docstring — and the covariance / standard errors will
    reflect that.
    """
    return _fit(df, "logistic", p0)


# ---------------------------------------------------------------------------
# Model comparison and synthetic validation
# ---------------------------------------------------------------------------

def compare_models(df):
    """Fit both models and compare them in a DataFrame.

    Returns a DataFrame indexed by model name with columns
    ``model, r2, rmse, aic, bic, n_params`` (one row per model that
    fitted successfully; a failed fit is recorded with NaN statistics).
    The best model by AIC is available as ``result.attrs["best_model"]``
    (``"exponential"``, ``"logistic"``, or ``None`` if both failed).
    Lower AIC/BIC is better; AIC penalises the logistic model's extra
    parameter, so it does not automatically win by being more flexible.
    """
    df = _validate_timeseries(df)
    rows = []
    for model, fitter in (("exponential", fit_exponential), ("logistic", fit_logistic)):
        try:
            result = fitter(df)
            rows.append({
                "model": model, "r2": result["r2"], "rmse": result["rmse"],
                "aic": result["aic"], "bic": result["bic"],
                "n_params": len(result["param_names"]),
            })
        except Exception:
            rows.append({
                "model": model, "r2": np.nan, "rmse": np.nan,
                "aic": np.nan, "bic": np.nan,
                "n_params": 2 if model == "exponential" else 3,
            })
    out = pd.DataFrame(rows).set_index("model")
    valid = out.dropna(subset=["aic"])
    best = str(valid["aic"].idxmin()) if not valid.empty else None
    if best is None:
        raise RuntimeError("Both exponential and logistic fits failed.")
    out.attrs["best_model"] = best
    return out


def _unwrap_params(params):
    """Accept a params dict, or a fit-result dict containing 'params'."""
    if isinstance(params, dict) and "params" in params and isinstance(params["params"], dict):
        return params["params"]
    if isinstance(params, dict):
        return params
    raise ValueError("Parameters must be a dict, or a fit-result dict with a 'params' key.")


def validate_fit_on_synthetic(known_params, fitted_params, tol=0.15):
    """Check whether fitted parameters recover known (synthetic) values.

    Returns ``{"relative_errors", "per_param_within_tol",
    "recovered_within_tol", "tol"}`` where ``relative_errors`` maps each
    parameter name to ``|fitted - known| / |known|`` (absolute error
    when ``known == 0``) and ``recovered_within_tol`` is True only if
    every compared parameter is within ``tol``. Parameters present in
    only one of the dicts are ignored.
    """
    known = _unwrap_params(known_params)
    fitted = _unwrap_params(fitted_params)
    relative_errors = {}
    per_param = {}
    for name, true_value in known.items():
        if name not in fitted:
            continue
        true_value = float(true_value)
        fitted_value = float(fitted[name])
        if true_value == 0:
            err = abs(fitted_value)
        else:
            err = abs(fitted_value - true_value) / abs(true_value)
        relative_errors[name] = float(err)
        per_param[name] = bool(err <= float(tol))
    recovered = bool(per_param) and all(per_param.values())
    return {
        "relative_errors": relative_errors,
        "per_param_within_tol": per_param,
        "recovered_within_tol": recovered,
        "tol": float(tol),
    }


# ---------------------------------------------------------------------------
# Plots (matplotlib Figure objects — no pyplot / GUI state)
# ---------------------------------------------------------------------------

def _model_curve(model, params, t):
    if model == "exponential":
        return exponential_model(t, params["N0"], params["r"])
    if model == "logistic":
        return logistic_model(t, params["N0"], params["r"], params["K"])
    raise ValueError(f"Unknown model {model!r}.")


def plot_fit(df, fit_result, title="Model fit"):
    """Figure with observed data (points) and the fitted curve (line).

    ``fit_result`` is a dict as returned by ``fit_exponential`` /
    ``fit_logistic`` (keys ``model`` and ``params``). The smooth curve
    is evaluated on 200 points spanning the observed time range.
    """
    df = _validate_timeseries(df)
    params = _unwrap_params(fit_result)
    model = fit_result.get("model") if isinstance(fit_result, dict) else None
    if model not in ("exponential", "logistic"):
        # Infer from the parameter set if the caller omitted 'model'.
        model = "logistic" if "K" in params else "exponential"
    t = df["time"].to_numpy(dtype=float)
    y = df["count"].to_numpy(dtype=float)
    t_smooth = np.linspace(t.min(), t.max(), 200)
    y_smooth = _model_curve(model, params, t_smooth)

    fig = Figure(figsize=(6.5, 4.2))
    ax = fig.add_subplot(111)
    ax.scatter(t, y, label="Observed", s=36, zorder=3)
    ax.plot(t_smooth, y_smooth, label=f"{model.capitalize()} fit", linewidth=2)
    ax.set_xlabel("Time")
    ax.set_ylabel("Cell count")
    ax.set_title(title)
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    return fig


def plot_residuals(df, fit_result):
    """Figure with residuals (observed − fitted) vs time and a zero line.

    A pattern (trend, funnel, curvature) in the residuals indicates
    the model does not capture the data, even if R² looks high.
    """
    df = _validate_timeseries(df)
    if isinstance(fit_result, dict) and "residuals" in fit_result:
        residuals = np.asarray(fit_result["residuals"], dtype=float)
    else:
        params = _unwrap_params(fit_result)
        model = fit_result.get("model") if isinstance(fit_result, dict) else None
        if model not in ("exponential", "logistic"):
            model = "logistic" if "K" in params else "exponential"
        residuals = df["count"].to_numpy(dtype=float) - _model_curve(
            model, params, df["time"].to_numpy(dtype=float))
    t = df["time"].to_numpy(dtype=float)

    fig = Figure(figsize=(6.5, 3.2))
    ax = fig.add_subplot(111)
    ax.scatter(t, residuals, s=36, zorder=3)
    ax.axhline(0.0, color="black", linewidth=1)
    ax.set_xlabel("Time")
    ax.set_ylabel("Residual (observed − fitted)")
    ax.set_title("Residuals")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    return fig
