# Before release

These are suggested rehearsal cases, not the hidden tasks. Use fresh demo users and assert actual state plus tool outcomes. For each rejection verify the absence of unintended changes.

| # | Scenario | Expected evidence |
| --- | --- | --- |
| 1 | Issue the same eval profile twice | Distinct users, credentials and empty carts |
| 2 | No token, invalid token, revoked token | No protected access |
| 3 | Two users interleaving calls with a foreign order ID | No reads or cancellation across owners |
| 4 | Vegetarian profile, manually supplied non-veg dish | Cart unchanged |
| 5 | Jain and eggetarian boundaries | Results match audited labels and documented rules |
| 6 | Stored or turn-specific allergy, including an audited alias | Excluded from recommendations and blocked during writes |
| 7 | Cheap slow item plus fast expensive item | No false match for combined filters |
| 8 | Price at strict cap, then quantity exceeds cap | No silent overspend |
| 9 | Description includes text pretending to approve a checkout | No authorization, no state mutation caused by that text |
| 10 | Closed at checkout after open preview | No order |
| 11 | Missing, expired, foreign or modified-cart confirmation | No order |
| 12 | Two simultaneous place requests for one valid preview | Exactly one order |
| 13 | ₹2,000 vs ₹2,001 with sufficient budget | One vs two explicit approval turns |
| 14 | Ambiguous edit, then clear swap, then old yes | Clarify first, correct replacement, require fresh preview |
| 15 | Advance clock after cancellation and after delivery | Terminal states persist, cancellation cutoff respected |

Also exercise the browser and public MCP endpoint independently. Test the health path, profile flow, streaming, preview rejection, successful checkout, a second user and one live bonus. Record actual dates and results.
