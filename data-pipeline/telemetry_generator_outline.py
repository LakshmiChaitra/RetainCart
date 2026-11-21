"""
Outline for the synthetic cart telemetry generator (Member 1).
The real version will be built in the core sprint (Nov 17-20).
"""

# One row = one item (one size of one product) inside one shopping cart session.
COLUMNS = [
    "session_id",                # unique id of the cart session, e.g. "sess_00001"
    "user_id",                   # shopper id, e.g. "usr_104"
    "sku_id",                    # product id, matches sku_fit_profiles.sku_id
    "size",                      # S, M, L or XL
    "quantity",                  # number of units, usually 1
    "sku_sizing_skew",           # -1.0 (runs small) to +1.0 (runs large), from reviews
    "review_fit_variance",       # 0.0 to 1.0, how much reviewers disagree on sizing
    "is_bracketed_item",         # 1 if the cart has 2+ sizes of this same sku_id, else 0
    "user_hist_return_rate",     # 0.0 to 1.0, shopper's smoothed past return rate
    "price_to_category_ratio",   # price divided by median price of its category (> 0)
    "is_returned",               # target: 1 if the item was returned, else 0
]


def generate_cart_telemetry(n_sessions=25000, sku_table=None, bracket_rate=0.25, seed=42):
    """
    Build fake but realistic cart sessions and return a table with the COLUMNS above.

    n_sessions   : how many cart sessions to create (25,000 for training,
                   5,000 for the holdout test set)
    sku_table    : the product table (sku_id, price, category, sizing skew, fit variance)
    bracket_rate : share of sessions where the shopper adds 2+ sizes of one product
    seed         : fixed number so the data is the same every time it runs
    """
    raise NotImplementedError("To be built on Nov 17-20")


if __name__ == "__main__":
    print("Planned columns:", len(COLUMNS))
    for name in COLUMNS:
        print("-", name)