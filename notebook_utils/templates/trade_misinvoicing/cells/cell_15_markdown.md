## 4. Feature Engineering
We build five core transaction risk indicators:
1. **Unit Price (PPU):** $\text{trade\_value} / \text{quantity}$
2. **Price Deviation from Peer Group Median:** The price difference from the commodity's median unit price.
3. **Weight to Value Ratio:** $\text{net\_weight} / \text{trade\_value}$ (Phantom Shipping indicator).
4. **Corridor Risk Score:** Historical fraud rate calculated per origin-destination country pair.
5. **Settlement Failure Flag:** Smart contract or confirmation latency anomaly.
