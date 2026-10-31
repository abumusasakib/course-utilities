# Project Proposal: ML-Based Detection of Trade Mis-Invoicing Over-Invoicing and Under-Invoicing Detection

**Student:** Abu Musa Sakib | **Course:** CSE 904 | **Phase:** 1

---

## A. Problem Understanding

Trade-Based Money Laundering (TBML) is a "white-collar crime" exploiting the complexity of global trade to disguise illicit fund movements through **collusion between buyers and sellers** to manipulate commercial invoices [2][9].

1. **Over-Invoicing**: Exporters invoice above fair market value to transfer excess funds abroad (capital flight) or integrate criminal proceeds as legitimate revenue [1][2]. Prevails in **high-tax product categories** (e.g., electronics, luxury goods) or humanitarian permitted goods where price volatility masks 400%–1000% markups [8][9].

2. **Under-Invoicing**: Declaring values below market rates to evade customs duties/VAT or facilitate hidden capital flight [4]. This often involves **quantity manipulation** (Short Shipping) or "U-Boating" through circuitous transshipment routes to avoid returning duties [9].

3. **Institutional Importance**: **Banks** are primary gatekeepers facing regulatory risk; **Customs** must protect fiscal integrity against the $8.7T Global Value Gap; **FIUs** monitor shell companies that operate out of mass-registration addresses to layer transactions [7][8].

4. **Risk Indicators**: Mis-invoicing converges on high-value/low-volume goods (harder to verify), "secrecy jurisdiction" routes, and illogical **weight-to-value ratios** (e.g., industrial machinery priced as scrap or "Phantom Shipping" where no physical cargo exists) [4][8][9].

## B. Data Strategy

The project uses a hybrid strategy combining the **GlobalTradeSettleNet** repository [6] (5,000+ records) with synthetic enrichment.

**Available Fields**: `transaction_id`, `origin_country`, `destination_country`, `commodity` (product category), `trade_value_usd` (declared value), `currency`, `exchange_rate`, `payment_method`, `start_timestamp`/`end_timestamp` (transaction dates), `settlement_time_sec`, `fraud_flag` (label), and IoT/blockchain fields (`smart_contract_status`, `mqtt_confirmation_received`).

**Limitations**: The dataset lacks `Quantity`, `Unit_of_Measurement`, `Net_Weight`, and dedicated `Importer/Exporter` entity identifiers. We will synthetically generate `Quantity` and `Net_Weight` by mapping each `commodity` to realistic Gaussian price-per-unit distributions (e.g., "Machinery" exhibits high unit price/low volume vs. "Food" with low unit price/high volume). Following the **GFI Mirror Analysis** [1], we will simulate "Export-side" records to calculate the **Global Value Gap**.

**Normal vs. Suspicious Representation**: Normal transactions (majority class, ~98%) will follow realistic price distributions within expected ranges for each commodity-corridor pair. Suspicious records will be injected as: (i) Valuation anomalies (1.5x–5x price markups above commodity median), (ii) Physical discrepancies (high value with near-zero synthetic weight simulating Phantom Shipping), and (iii) Settlement failures (correlation of fraud labels with `smart_contract_status` or `mqtt_confirmation` failures) [3].

**Assumptions**: We assume a fraud prevalence of ~1-2%, consistent with FATF estimates. Synthetic `Quantity` values assume commodity-specific log-normal distributions calibrated from publicly available trade statistics. The `fraud_flag` in the primary dataset is treated as reliable ground truth.

## C. Methodological Approach

We propose a **Hybrid Framework** tailored to the high-cardinality and long-tailed nature of trade data:

1. **Robust Z-Score (Statistical)**: Using Median Absolute Deviation (MAD) for `trade_value_usd` [6]. MAD is resilient to the extreme price outliers of commodity markets, preventing model skew.
2. **Isolation Forest (Unsupervised)**: To detect rare, asymmetric anomalies in **Nominal** fields (origin-destination corridors). It isolates "few and different" observations in high-dimensional space without assuming normal distribution [5].
3. **Random Forest (Supervised)**: A final classification layer trained on the labeled data to handle non-linear relationships between prices, latencies, and settlement statuses [6].

**Risk Scoring**: Each layer produces a normalized score in $[0,1]$: a MAD-based deviation score, an Isolation Forest anomaly score, and a Random Forest fraud probability. The final **Composite Risk Score** is a weighted average of these three scores, and transactions exceeding a calibrated threshold are flagged for review.

**Justification**: This combination handles the "curse of dimensionality" from 100+ countries while bridging the "Mirror Gap" via regression-based normalization [1].

## D. Feature Design

Indicators derived from raw attributes [6] and synthetic expansions to target TBML vectors:

* **Valuation**: `unit_price = trade_value_usd / quantity`; **Price Deviation from Peer Group Median** (peer groups defined by `commodity` category, isolating anomalies from naturally expensive categories like Machinery vs. Textiles); and **Currency-Normalized Values** (using `exchange_rate` to standardize to USD) [8].

* **Physical/Quantity**: **Quantity Anomaly** (mismatch between synthetic `Net_Weight` and declared units) and **Transaction Value Spikes** (identifying sudden "bursts" of illicit capital flight within a corridor) [9].

* **Behavioral**: **Country-Based Risk** (transshipment routes [7]); **Product Risk** (dual-use/high-tax goods); and **Trader Velocity** (frequency of transactions by the same entity within a 30-day window to detect shell company layering) [7].

## E. Evaluation Plan

Given that fraud is rare (~1-2%), we avoid Accuracy and prioritize a layered evaluation:

1. **Metrics**: **Precision** (minimizing bank investigator workload) and **Recall** (ensuring customs catch all evasion). We will also monitor **F1-Score** and the **Confusion Matrix** to visualize TP vs FP distribution [3].

2. **Alternative Validation**: **Synthetic "Plant-and-Recover"** (measuring detection rates for injected ground-truth anomalies); **PCA/t-SNE Visualization** (verifying flagged points are distant from normal trade clusters); and **Manual Anomaly Interpretation** of top-50 risk scores to validate business logic [5].

3. **Explainability**: For each flagged transaction, we will extract **feature importance rankings** from the Random Forest model and generate rationales (e.g., "Flagged due to 500% deviation from Chemicals peer median and origin-destination corridor risk score of 0.92"). This ensures findings are actionable for compliance officers and legally defensible [3].

---

### Key References

1. GFI (2023). *Mirror Analysis Methodology*. <https://gfintegrity.org/reports/methodology/trade-misinvoicing-mirror-analysis/>
2. FATF (2020). *TBML: Trends and Developments*. <https://www.fatf-gafi.org/en/publications/Methodsandtrends/Trade-basedmoneylaundering.html>
3. World Bank (2022). *Customs Fraud Analytics*. <https://documents1.worldbank.org/curated/en/099620406292240740/pdf/P1775650dee7260108e110cfa28a1cdbe3.pdf>
4. World Customs Journal (2021). *Trade Mis-invoicing Analysis*. <https://www.worldcustomsjournal.org/article/116214-identifying-trade-mis-invoicing-through-customs-data-analysis/>
5. Meenakshi, D. (2023). *Invoice Anomaly Detection*. <https://medium.com/@dasarimeenakshi/inv-anomaly-detection-using-ml-5dc35e47c497>
6. Kaggle (2024). *GlobalTradeSettleNet Dataset*. <https://www.kaggle.com/datasets/ziya07/globaltradesettlenet>
7. FATF-Egmont (2021). *TBML Risk Indicators*. <https://www.fatf-gafi.org/en/publications/Methodsandtrends/Trade-based-money-laundering-indicators.html>
8. ADB (2024). *Fight Against TBML*. <https://www.adb.org/publications/fight-against-trade-based-money-laundering>
9. Simmons & Simmons (2023). *TBML Overview*. <https://files.simmons-simmons.com/api/get-asset/Trade_based_money_laundering.pdf?id=bltf46079bfc4e90532>
