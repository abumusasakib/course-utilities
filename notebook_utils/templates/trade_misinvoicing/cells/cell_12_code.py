cleaner = DataCleaner()
# Apply whitespace stripping, date parsing, deduplication, quantity/weight synthesis, and mirror simulation
df = cleaner.clean_all(df)
print('Data cleaning, synthetic quantity/weight expansion, and mirror simulation complete!')
df.head()
