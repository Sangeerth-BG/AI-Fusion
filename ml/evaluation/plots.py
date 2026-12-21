"""Readable actual-count confusion matrices, including all fifteen CIC classes."""
from pathlib import Path

import numpy as np


def save_confusion_matrix(metrics, title, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import ConfusionMatrixDisplay
    labels = metrics["class_labels"]
    figure, axis = plt.subplots(figsize=(max(8, len(labels) * .95), max(6, len(labels) * .8)))
    ConfusionMatrixDisplay(np.asarray(metrics["confusion_matrix"]), display_labels=labels).plot(
        ax=axis, xticks_rotation=55, values_format="d", text_kw={"fontsize": 7 if len(labels) > 10 else 9})
    axis.tick_params(axis="both", labelsize=8 if len(labels) > 10 else 10)
    axis.set_title(title)
    figure.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150)
    plt.close(figure)
