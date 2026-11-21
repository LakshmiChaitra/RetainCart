import numpy as np
from xgboost import DMatrix
from app.services.model_service import ModelService


def test_native_explanations_sum_to_raw_tree_prediction():
    model = ModelService()
    model.load_model()
    items = [dict(sku_sizing_skew=-0.1, review_fit_variance=0.15,
                  is_bracketed_item=bracket, user_hist_return_rate=history,
                  price_to_category_ratio=1.1)
             for bracket, history in [(0, 0.0), (0, 0.45), (1, 0.45), (1, 0.95)]]
    features = model._build_features(items)
    matrix = DMatrix(features)
    contributions = model.explainer.predict(matrix, pred_contribs=True)
    raw_prediction = model.explainer.predict(matrix, output_margin=True)
    np.testing.assert_allclose(contributions.sum(axis=1), raw_prediction, atol=1e-5)
    output = model.predict_and_explain(items)
    assert all(0 <= row['return_probability'] <= 1 for row in output)
    assert all(len(row['top_drivers']) == 3 for row in output)
