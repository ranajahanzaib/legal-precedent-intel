# Citation resolution

The API extracts reporter citations with Eyecite and keeps each occurrence's original character offsets and nearby text. It then submits the input to CourtListener's documented citation lookup service when enabled. A single upstream cluster is represented as `exact_match`; multiple clusters are `ambiguous`; a missing or unsupported provider result remains unresolved. The UI requires the researcher to decide what to retain, investigate, replace, or drop.

Case-name-only, `Id.`, and `supra` resolution are not implemented. The current UI supports a maximum request size of 64,000 characters. Private brief text should not be sent to a deployment unless its provider terms and privacy settings have been reviewed.
