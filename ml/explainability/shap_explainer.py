import numpy as np


def explain(bundle, transformed, class_index):
    """SHAP values explain the chosen model class, not the real-world cause of an attack."""
    try:
        import shap
        explainer = shap.TreeExplainer(bundle["model"])
        result = explainer(transformed, check_additivity=False)
        values = np.asarray(result.values)
        if values.ndim == 3:
            contributions = values[0, :, class_index]
        elif values.ndim == 2:
            # Binary XGBoost explains log-odds for class 1; negate for class 0.
            contributions = values[0] if class_index == 1 else -values[0]
        else:
            raise ValueError("Unsupported SHAP output dimensions")
        names = bundle["preprocessor"].get_feature_names_out()
        indices = np.argsort(np.abs(contributions))[::-1][:10]
        features = [{"feature": str(names[i]), "value": float(transformed[0, i]),
                     "contribution": float(contributions[i]),
                     "direction": "supports" if contributions[i] >= 0 else "opposes"} for i in indices]
        top = ", ".join(f"{f['feature']} ({f['direction']})" for f in features[:3])
        return {"status": "available", "method": "SHAP TreeExplainer", "class_index": int(class_index),
                "output_space": "tree model output (probability for RF; raw margin/log-odds for XGBoost)",
                "features": features, "text": f"The most influential transformed features for this class were {top}.",
                "caution": "SHAP explains the model prediction and does not prove the real-world cause of an attack."}
    except (ImportError, ValueError, TypeError, NotImplementedError, AssertionError) as exc:
        return {"status": "unavailable", "reason": type(exc).__name__,
                "text": "This installed model/SHAP combination does not support a verified explanation."}
