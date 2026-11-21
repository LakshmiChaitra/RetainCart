import csv
import json
from decimal import Decimal
from pathlib import Path


def test_storefront_prices_match_backend_seed():
    root = Path(__file__).resolve().parents[2]
    frontend = json.loads((root / 'frontend-ui/src/data/catalog.json').read_text())
    with (root / 'data-pipeline/sku_fit_profiles.csv').open() as stream:
        seed = {row['sku_id']: row for row in csv.DictReader(stream)}
    for product in frontend:
        for field in ['price', 'unit_cost']:
            assert Decimal(str(product[field])) == Decimal(seed[product['sku_id']][field])
        assert (root / 'frontend-ui/public' / product['image'].lstrip('/')).is_file()
