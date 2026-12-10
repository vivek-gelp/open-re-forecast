# 0001: Own repo, own database, APIs between products

Date: 10 Dec 2026. Decided by: Vivek.

- One repository per product ("Create one repo for each project").
- Separate databases per product, linked by plant id.
- No shared code between repositories: a product that needs another's output pulls it from that product's API or MCP server.

Consequences here: this product serves `plant-forecast/v1` (to Plant Ledger) and `weather/v1` (to the globe); it reads plants from the globe's plants API. The plant PV model is written in this repo (pvlib) rather than imported from Plant Ledger.
