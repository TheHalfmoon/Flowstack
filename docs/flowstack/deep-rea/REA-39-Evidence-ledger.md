# REA-39 · Evidence ledger

[Machine-readable ledger](evidence-ledger.json) contains 83 distinct locators. U is product evidence, S is source research, M is tool research and L is the local implementation track. IDs identify support, not certainty. A code observation in Flowstack says nothing about an upstream algorithm.

|Class|Count|Interpretation|
|---|---:|---|
|A|30|Verified from authorized source code, scoped by ID. Local experiment conclusions are E.|
|B|28|Official published statement, including terms. No independent performance guarantee.|
|C|7|Visible public observation only. Hidden controls and subsequent behavior stay unverified.|
|D|3|Multiple independent public reports. Preserve their dates and conflicting current statements.|
|E|10|Independent design, calculation or hypothesis.|
|F|5|Unknown, unresolved or unsupported.|

Use [traceability.csv](traceability.csv) to follow the nine engineering orders from source to acceptance. Join [functional-parity.csv](functional-parity.csv) on decision to recover a component's rule and check, then use [product-components.csv](product-components.csv) for the user transition. The local model catalog includes its own classification. Evidence records can support many components, so counts differ. Exclude research text and upstream examples from sample and training corpora.
