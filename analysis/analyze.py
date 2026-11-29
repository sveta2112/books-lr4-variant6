"""Сравнивает год первой публикации и число изданий в Open Library."""

import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from matplotlib import pyplot as plt
from matplotlib.ticker import FixedLocator, ScalarFormatter

matplotlib.use("Agg")

HERE = Path(__file__).resolve().parent
SEED = 604
PERMUTATIONS = 9_999


def clean(source):
    data = pd.read_csv(source)
    initial = len(data)
    for column in ("first_publish_year", "edition_count"):
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data["key"] = data["key"].astype("string").str.extract(r"(OL\d+W)$",
                                                           expand=False)
    data = data.dropna(subset=["key", "first_publish_year", "edition_count"])
    valid = (data["first_publish_year"].between(1500, 2025)
             & data["edition_count"].ge(1))
    data = data.loc[valid].drop_duplicates(subset="key")
    types = {"first_publish_year": "int64", "edition_count": "int64"}
    data = data.astype(types)
    return data, initial


def test_hypothesis(data):
    pairs = data[["first_publish_year", "edition_count"]]
    ranks = pairs.rank(method="average")
    spearman = float(ranks.corr().iloc[0, 1])
    # Корреляция рангов не меняется от центрирования и нормировки.
    centered = ranks.to_numpy() - ranks.mean().to_numpy()
    x, y = (centered / np.linalg.norm(centered, axis=0)).T
    rng = np.random.default_rng(SEED)
    exceedances = sum(abs(x @ rng.permutation(y)) >= abs(spearman) - 1e-12
                      for _ in range(PERMUTATIONS))
    return {
        "spearman": spearman,
        "p_value": (int(exceedances) + 1) / (PERMUTATIONS + 1),
        "permutations": PERMUTATIONS,
        "seed": SEED,
    }


def plot(data, output):
    x = data["first_publish_year"]
    y = data["edition_count"]
    plt.rcParams["font.family"] = "DejaVu Sans"
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.15), layout="constrained",
                             gridspec_kw={"width_ratios": [1.35, 1]})
    axes[0].scatter(x, y, s=21, alpha=.53, color="#1d6485", edgecolors="none")
    axes[0].set_title("Год публикации и число изданий")
    axes[0].set_xlabel("Год первой публикации")
    axes[0].set_ylabel("Изданий в каталоге")
    axes[0].set_yscale("log")
    ticks = [n for n in (1, 2, 5, 10, 20, 50, 100) if n <= y.max()]
    axes[0].yaxis.set_major_locator(FixedLocator(ticks))
    axes[0].yaxis.set_major_formatter(ScalarFormatter())
    frequency = y.value_counts().sort_index()
    common = frequency.reindex(range(1, 6), fill_value=0)
    axes[1].bar(["1", "2", "3", "4", "5", "6+"],
                [*common, int(frequency.loc[frequency.index >= 6].sum())],
                color="#207389")
    axes[1].set_title("Распределение по числу изданий")
    axes[1].set_xlabel("Изданий в каталоге")
    axes[1].set_ylabel("Число произведений")
    for ax in axes:
        ax.grid(axis="y", alpha=.25)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)


def analyze(source, output):
    output.mkdir(parents=True, exist_ok=True)
    data, initial = clean(source)
    result = {
        "received": initial,
        "included": len(data),
        "excluded": initial - len(data),
        "min_year": int(data["first_publish_year"].min()),
        "max_year": int(data["first_publish_year"].max()),
        "median_editions": float(data["edition_count"].median()),
        "max_editions": int(data["edition_count"].max()),
        "single_edition_count": int(data["edition_count"].eq(1).sum()),
        **test_hypothesis(data),
    }
    data.to_csv(output / "prepared.csv", index=False, encoding="utf-8-sig")
    plot(data, output / "charts.png")
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n",
                                          encoding="utf-8")
    return result


if __name__ == "__main__":
    print(analyze(HERE / "data" / "openlibrary_chess_problems.csv",
                  HERE / "results"))
