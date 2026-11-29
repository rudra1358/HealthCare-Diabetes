"""Split the trained pipeline into deployable pieces.

best_fraud_pipeline.pkl = sklearn preprocessing + CatBoostClassifier.
Loading it needs the catboost package (~270 MB), which pushes the app past
Vercel's function size limit. This script, run once locally where catboost
is installed, produces:

  preprocessor.pkl   - the fitted ColumnTransformer (needs only scikit-learn)
  catboost_model.py  - the trained trees exported as plain Python (no imports)

app.py loads these two instead of the full pipeline. Predictions are
identical; the script checks that before finishing.

Run:  pip install catboost  &&  python export_model.py
"""
import math

import joblib
import numpy as np
import pandas as pd

pipeline = joblib.load("best_fraud_pipeline.pkl")
preprocessor = pipeline.named_steps["preprocessor"]
classifier = pipeline.named_steps["model"]

joblib.dump(preprocessor, "preprocessor.pkl")
classifier.save_model("catboost_model.py", format="python")

# Sanity check: exported model must match the original pipeline.
import catboost_model  # noqa: E402  (file was just written)

data = pd.read_csv("diabetes_prediction_dataset.xls")
data = data[data["smoking_history"] != "No Info"].sample(2000, random_state=1)
X = data.drop(columns="diabetes")

expected = pipeline.predict_proba(X)[:, 1]
features = preprocessor.transform(X)
features = features.toarray() if hasattr(features, "toarray") else features
actual = np.array(
    [1 / (1 + math.exp(-catboost_model.apply_catboost_model(list(row)))) for row in features]
)
assert np.allclose(expected, actual), "Exported model does not match the pipeline"
print(f"OK - max probability difference: {np.abs(expected - actual).max():.2e}")
