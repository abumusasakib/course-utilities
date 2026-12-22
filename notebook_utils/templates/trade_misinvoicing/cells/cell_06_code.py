# Calculate mean of the settlement_time_sec column
mean_settlement_sec = df['settlement_time_sec'].mean()
mean_settlement_hours = mean_settlement_sec / 3600.0
print(f'Derived Baseline Backlog Bottleneck:')
print(f'Average Settlement Time: {mean_settlement_sec:.2f} seconds ({mean_settlement_hours:.2f} hours)')
