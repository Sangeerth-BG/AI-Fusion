import numpy as np
from sklearn.metrics import (accuracy_score, average_precision_score, balanced_accuracy_score,
                             classification_report, confusion_matrix, f1_score, precision_recall_curve,
                             precision_recall_fscore_support, roc_auc_score, roc_curve)
from sklearn.preprocessing import label_binarize


def evaluate(y, predicted, probabilities, labels):
    precision, recall, f1, _ = precision_recall_fscore_support(y, predicted, average="weighted", zero_division=0)
    matrix = confusion_matrix(y, predicted, labels=np.arange(len(labels)))
    rates = {}
    for index, label in enumerate(labels):
        tp = matrix[index, index]
        fn = matrix[index].sum() - tp
        fp = matrix[:, index].sum() - tp
        tn = matrix.sum() - tp - fn - fp
        rates[str(label)] = {"false_positive_rate": float(fp / (fp + tn)) if fp + tn else None,
                             "false_negative_rate": float(fn / (fn + tp)) if fn + tp else None}
    results = {"accuracy": float(accuracy_score(y, predicted)),
               "balanced_accuracy": float(balanced_accuracy_score(y, predicted)),
               "precision": float(precision), "recall": float(recall), "f1": float(f1),
               "macro_f1": float(f1_score(y, predicted, average="macro", zero_division=0)),
               "weighted_f1": float(f1), "confusion_matrix": matrix.tolist(), "class_labels": list(labels),
               "classification_report": classification_report(y, predicted, labels=np.arange(len(labels)),
                   target_names=list(labels), output_dict=True, zero_division=0),
               "per_class_error_rates": rates, "roc_auc": None, "pr_auc": None,
               "curves": {}, "score_note": "Uncalibrated model scores; not verified attack probabilities"}
    # Compute one-vs-rest curves only for classes with positives and negatives in this test set.
    aucs, aps = [], []
    for index, label in enumerate(labels):
        target = (np.asarray(y) == index).astype(int)
        if len(np.unique(target)) != 2:
            continue
        score = probabilities[:, index]
        fpr, tpr, _ = roc_curve(target, score)
        p, r, _ = precision_recall_curve(target, score)
        stride = max(1, len(p) // 150)
        aucs.append(float(roc_auc_score(target, score)))
        aps.append(float(average_precision_score(target, score)))
        results["curves"][str(label)] = {"fpr": fpr.tolist(), "tpr": tpr.tolist(),
                                          "precision": p[::stride].tolist(), "recall": r[::stride].tolist()}
    if aucs:
        results["roc_auc"], results["pr_auc"] = float(np.mean(aucs)), float(np.mean(aps))
    results["auc_definition"] = "Macro one-vs-rest ROC-AUC and average precision over evaluable classes"
    return results
