import argparse, json
import numpy as np
from scipy.ndimage import distance_transform_edt, binary_erosion
from scipy.stats import pearsonr, ttest_rel


def scores(pred, target):
    a, b = pred.astype(bool), target.astype(bool)
    tp = int((a & b).sum())

    def ratio(x, y):
        return float(x / y) if y else None

    hd = None
    if a.any() and b.any():
        u, v = a ^ binary_erosion(a), b ^ binary_erosion(b)
        hd = float(
            max(
                distance_transform_edt(~u)[v].max(), distance_transform_edt(~v)[u].max()
            )
        )
    return dict(
        dice=ratio(2 * tp, a.sum() + b.sum()),
        iou=ratio(tp, (a | b).sum()),
        precision=ratio(tp, a.sum()),
        recall=ratio(tp, b.sum()),
        hausdorff_px=hd,
    )


def compare(path):
    import pandas as pd

    df = pd.read_csv(path)
    for name, d in df.groupby("metric"):
        a, b = d[["predicted", "reference"]].dropna().to_numpy(float).T
        if len(a) < 2:
            raise ValueError("At least two independent pairs required")
        err = a - b
        yield dict(
            metric=name,
            n=len(a),
            mae=np.abs(err).mean(),
            rmse=np.sqrt(np.mean(err**2)),
            correlation=pearsonr(a, b).statistic if a.std() and b.std() else None,
            paired_p=ttest_rel(a, b).pvalue if err.std() else None,
            bias=err.mean(),
            agreement_limits=[
                err.mean() + sign * 1.96 * err.std(ddof=1) for sign in [-1, 1]
            ],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv")
    print(json.dumps(list(compare(parser.parse_args().csv)), indent=2, allow_nan=False))
