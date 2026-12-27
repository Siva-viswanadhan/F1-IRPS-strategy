"""Train residual regressors and evaluate frozen models on later races."""

import argparse
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

import joblib
import numpy as np
import sklearn
import xgboost
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LinearRegression
from sklearn.base import clone
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer

from .pace_data import dataset, features, relative_inputs, series

SEED = 42
VERSION = "pace-v1"


def fit(samples: list, relative: bool = True) -> dict:
    """Train corrections to the rolling median. All encoders fit on training only."""
    x = [s["x"] for s in samples]
    y = [s["y"] - s["x"]["median_s"] for s in samples]
    candidates = {
        "linear": LinearRegression(),
        "forest": RandomForestRegressor(n_estimators=80, min_samples_leaf=12,
                                        max_depth=9, random_state=SEED, n_jobs=1),
        "boost": GradientBoostingRegressor(n_estimators=80, max_depth=2,
                                           loss="absolute_error", random_state=SEED),
        "xgb": xgboost.XGBRegressor(n_estimators=80, max_depth=3, learning_rate=.06,
                                    n_jobs=1, random_state=SEED, objective="reg:absoluteerror"),
    }
    models = {"median": None}
    for name, regressor in candidates.items():
        models[name] = make_pipeline(DictVectorizer(sparse=False), regressor).fit(x, y)
        if relative:
            models["relative_" + name] = make_pipeline(
                FunctionTransformer(relative_inputs), DictVectorizer(sparse=False),
                clone(regressor)).fit(x, y)
    return models


def forecast(model, inputs: list) -> np.ndarray:
    """Return seconds for one or more as-of feature dictionaries."""
    base = np.array([x["median_s"] for x in inputs], dtype=float)
    result = base if model is None else base + model.predict(inputs)
    if not np.all(np.isfinite(result) & (result > 0)):
        raise ValueError("Invalid lap forecast")
    return result


def metrics(errors: np.ndarray) -> dict:
    """Summarize predicted minus observed seconds and absolute error tails."""
    absolute = np.abs(errors)
    return dict(n=len(errors), mae=float(absolute.mean()), rmse=float(np.sqrt((errors**2).mean())),
                bias=float(errors.mean()), **{f"p{q}_abs": float(np.percentile(absolute, q))
                                             for q in (50, 90, 95, 99)})


def evaluate(models: dict, samples: list) -> dict:
    """Report paired comparisons on identical labels, including group diagnostics."""
    groups = {field: defaultdict(list) for field in ("driver", "circuit", "compound")}
    for i, row in enumerate(samples):
        for field in groups:
            groups[field][row[field]].append(i)
    x = [s["x"] for s in samples]
    y = np.array([s["y"] for s in samples])
    scores = {}
    for name, model in models.items():
        errors = forecast(model, x) - y
        scores[name] = {"overall": metrics(errors)}
        for field, indexes in groups.items():
            scores[name][field] = {key: metrics(errors[ii]) for key, ii in indexes.items()}
    for result in scores.values():
        for metric in ("mae", "rmse"):
            result[metric + "_vs_median"] = result["overall"][metric] - scores["median"]["overall"][metric]
    return scores


def train(db: Path, keys: list, out: Path, validation: int = 2, test: int = 2,
          relative: bool = True) -> dict:
    """Reserve latest events for test and preceding events for model selection."""
    if min(validation, test) < 1 or len(keys) <= validation + test:
        raise ValueError("Need nonempty training, validation and test partitions")
    races = dataset(db, keys)
    splits = dict(train=races[:-(validation+test)], validation=races[-(validation+test):-test],
                  test=races[-test:])
    rows = {k: [s for race in v for s in race["samples"]] for k, v in splits.items()}
    models = fit(rows["train"], relative)
    scores = evaluate(models, rows["validation"])
    selected = min(scores, key=lambda k: scores[k]["overall"]["mae"])
    report = dict(
        version=VERSION, seed=SEED, selected=selected, selection="lowest validation MAE",
        libraries=dict(sklearn=sklearn.__version__, xgboost=xgboost.__version__, numpy=np.__version__),
        features=sorted(rows["train"][0]["x"]),
        encoded_features={k: m[-2].get_feature_names_out().tolist()
                          for k, m in models.items() if m is not None},
        splits={k: [{a: b for a, b in r.items() if a != "samples"} for r in v]
                for k, v in splits.items()},
        validation=scores, test=evaluate(models, rows["test"]),
    )
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(dict(version=VERSION, models=models, selected=selected), out / "models.joblib")
    (out / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")
    return report


def load(path: Path) -> dict:
    """Load a trusted local joblib bundle only."""
    bundle = joblib.load(path)
    if bundle["version"] != VERSION:
        raise ValueError("Incompatible model version")
    return bundle


def predict(bundle: dict, completed: list, name: str = "") -> float:
    """Issue a forecast from one driver's completed rows through an eligible lap."""
    history = series(completed)
    if not history or history[-1] is not completed[-1]:
        raise ValueError("Forecast origin must be an eligible completed lap")
    model = bundle["models"][name or bundle["selected"]]
    return float(forecast(model, [features(history)])[0])


def main() -> None:
    """Train on explicit race IDs or replay a prediction at a historical cutoff."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("data/processed/history.sqlite3"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/pace-v1-ten"))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--train", type=int, nargs="+")
    mode.add_argument("--predict", type=int, nargs=3, metavar=("SESSION", "CAR", "AFTER_LAP"))
    parser.add_argument('--original-only', action='store_true')
    parser.add_argument("--model", default="")
    parser.add_argument("--validation", type=int, default=2)
    parser.add_argument("--test", type=int, default=2)
    args = parser.parse_args()
    if args.train:
        report = train(args.db, args.train, args.out, args.validation, args.test, not args.original_only)
        print("Selected", report["selected"])
        for split in ("validation", "test"):
            for name, score in report[split].items():
                print(split, name, score["overall"])
    else:
        bundle = load(args.out / "models.joblib")
        with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(r) for r in db.execute(
                "SELECT * FROM laps WHERE session_key=? AND driver_number=? "
                "AND lap_number<=? ORDER BY lap_number", args.predict)]
        if not rows or rows[-1]["lap_number"] != args.predict[2]:
            parser.error("Missing forecast origin")
        print(json.dumps(dict(model=args.model or bundle["selected"],
                              next_valid_lap_s=predict(bundle, rows, args.model))))


if __name__ == "__main__":
    main()
