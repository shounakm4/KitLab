# Trained recommendation integration

`KITLAB_ADDON_RANKER = "storefront.ml_ranker.rank_addons"` connects the trained
pipeline to the shared `recommend_addons(package, start, end, selected, user=None)`
interface. The ranker returns integer candidate IDs only; stock, prices, add buttons
and quote validation remain controlled by the storefront. It has no database writes.

The ranker uses only actual Completed event timestamps earlier than now and accepted
requirement names. Customers without personal history return no model ordering and
use earlier category/equipment popularity. Missing artifacts, incompatible versions,
unknown vocabulary and inference errors also fall back. No raw CSV is used in requests.

Selected/included equipment types are excluded. The three displayed suggestions are
checked together with existing selections. The normal suggested_addon form button
preserves current inputs, works without JavaScript and reruns the normal quote.
The panel hides when no extras qualify. Existing stale-choice JavaScript is retained.

Partner whole-kit return is now available in main. Completion must remain atomic with
one earning and a Completed event, which is the remaining Day 8 integration. Shared
accounts are set up with a private local credential file; no passwords are in Git.
