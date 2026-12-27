"""Render static research figures and Markdown tables from the frozen evaluation outputs."""
import json

from .pit_v3_data import OUT

ARMS = {"v1": "V1 age", "v2": "V2 combined", "pooled": "Pooled",
        "v1_cal": "V1 adjusted", "v2_cal": "V2 adjusted"}
SAMPLES = {"validation": "Validation", "review": "Previous review", "test": "New test"}


def figure(report):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    palette = ["#155aaa", "#ba471c", "#61717b", "#16796b", "#904292"]
    for col, (key, title) in enumerate(SAMPLES.items()):
        counts = report[key]["counts"]
        top, bottom = axes[:, col]
        top.set_title(f"{title}   ·   {counts['positive']:,} / {counts['known']:,}", pad=12)
        top.plot([0, 1], [0, 1], ":", color="#8e99a2")
        for color, (arm, label) in zip(palette, ARMS.items()):
            r = report[key]["models"][arm]
            bins = r["horizons"]["6"]["bins"]
            style = "--" if arm.endswith("_cal") else "-"
            top.plot([b["predicted"] for b in bins], [b["observed"] for b in bins],
                     linestyle=style, color=color, label=label, lw=1.4)
            top.scatter([b["predicted"] for b in bins], [b["observed"] for b in bins],
                        s=[9+85*b["n"]/counts["known"] for b in bins], color=color)
            pr = r["rolling_pr"]
            bottom.step(pr["recall"][:-1], pr["precision"][:-1], where="post", color=color,
                        linestyle=style, lw=1.2)
            if arm == "pooled":
                bottom.scatter(pr["recall"][0], pr["precision"][0], color=color, zorder=4)
        for ax in (top, bottom):
            ax.set(xlim=(-.02, 1.02), ylim=(-.02, 1.02))
            ax.grid(alpha=.15)
            ax.spines[["right", "top"]].set_visible(False)
        top.set_xlabel("Mean predicted probability")
        bottom.set_xlabel("Recall")
    axes[0, 0].set_ylabel("Observed frequency")
    axes[1, 0].set_ylabel("Precision")
    fig.suptitle("Six-lap pit forecasts    /    reliability and precision–recall", fontsize=17, y=.97)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="lower center", ncol=5, frameon=False)
    fig.subplots_adjust(top=.85, bottom=.13, hspace=.34, wspace=.23)
    fig.savefig(OUT/"calibration.png", dpi=155)
    plt.close(fig)


def tables(coverage, splits, report):
    lines = []

    def line(items):
        def fmt(x):
            if x is None:
                return "—"
            return f"{x:.4f}" if isinstance(x, float) else str(x)
        lines.append("| "+" | ".join(map(fmt, items))+" |")

    def table(title, headers, rows):
        lines.extend(["", "### "+title, ""])
        line(headers.split())
        line(["---"]*len(headers.split()))
        for row in rows:
            line(row)

    table("Race coverage", "Year Key Circuit Store Laps Missing-tyre Stints Visits Confirmed Inferred Uncertain RC SC VSC Unsafe",
          ([r["season"], r["key"], r["circuit"], "new" if r["added"] else "old", r["laps"],
            r["tyre_missing"], r["stints"], r["pits"], r["confirmed"], r["inferred"], r["uncertain"],
            r["control"], r["triggers"].get("sc", 0), r["triggers"].get("vsc", 0), len(r["unsafe"])]
           for r in sorted(coverage.values(), key=lambda d: d["start"])))
    groups = [("Historical "+name, d) for name, d in splits.items()]
    groups.extend((label, report[name]["counts"]) for name, label in SAMPLES.items())
    table("Race partitions", "Purpose Sessions Races Laps Origins Known Positives Confirmed",
          ([name, ", ".join(map(str, d["keys"])), d["races"], d["laps"], d["opportunities"],
            d["known"], d["positive"], d["confirmed"]] for name, d in groups))
    for name, title in SAMPLES.items():
        models = report[name]["models"]
        table(title+" rolling horizons", "Forecast Laps Known Positive Brier Log-loss ECE Precision Recall F1",
              ([ARMS[a], h, d["n"], d["positive"], d["brier"], d["log_loss"], d["ece"],
                d["precision"], d["recall"], d["f1"]] for a, m in models.items()
               for h, d in m["horizons"].items()))
        table(title+" distinct stops", "Forecast Policy Cutoff Hits Misses False Precision Recall F1 False/race Misses/race",
              ([ARMS[a], policy, d["threshold"], d["hits"], d["missed"], d["false"], d["precision"],
                d["recall"], d["f1"], d["false_per_race"], d["missed_per_race"]]
               for a, m in models.items() for policy, d in
               (list(m["policies"].items())+([("original", m["original"])] if "original" in m else []))))
    table("Balanced threshold transfer to Mexico City", "Forecast Selected-on Cutoff Hits Misses False",
          ([ARMS[a], origin, d["threshold"], d["hits"], d["missed"], d["false"]]
           for a, m in report["validation"]["models"].items()
           for origin, spec in m["transfer"]["9877"].items() for d in [spec["balanced"]]))
    for sample in ("review", "test"):
        models = report[sample]["models"]
        table(SAMPLES[sample]+" calibration by group", "Group Known Positive V1-ECE V2-ECE Adjusted-V1-ECE Adjusted-V2-ECE Support",
              ([field+" / "+key, d["n"], d.get("positive", 0),
                *[models[a][field][key].get("ece") for a in ("v1", "v2", "v1_cal", "v2_cal")], d["status"]]
               for field in ("compound", "phase", "condition", "season", "circuit")
               for key, d in models["v1"][field].items()))
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    def load(name):
        return json.loads((OUT/(name+".json")).read_text(encoding="utf8"))
    metrics = load("metrics")
    figure(metrics)
    (OUT/"tables.md").write_text(tables(load("coverage"), load("splits"), metrics), encoding="utf8")
