# Fictional catalogue display names

business_names.csv supplies business brands and fictional collection addresses
for the optional 30-business website catalogue. Kit titles describe the kit only,
without a company prefix (for example, Presentation Essential Kit). They use the
existing category mapping in load_business_catalogue.py.

These businesses and addresses are invented for the demonstration. They are not
verified companies or collection locations. Addresses are labelled demo address.

The original ML training CSVs, source IDs, prices, categories, equipment vocabulary
and model artifact are unchanged. The sidecar is for website presentation only.

Fresh imports use these labels automatically. To update an existing imported
catalogue, run from app/:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_business_catalogue --refresh-names
```

The flag updates imported shop names/addresses and recognised old kit titles.
Custom kit titles are retained when they cannot be matched reliably. Accepted
booking snapshots, stock, passwords, prices and linked record IDs are preserved.
Without the flag, reruns keep all existing imported shop records unchanged.
