# Count null values per column to evaluate completeness
null_counts = df.isnull().sum()
completeness_pct = (1 - null_counts / len(df)) * 100

# Inspect column datatypes to check schema consistency
data_types = df.dtypes

# Compile the Data Quality Report DataFrame
dq_report = pd.DataFrame({
    'Feature': df.columns,
    'DataType': data_types.values,
    'NullCount': null_counts.values,
    'Completeness%': completeness_pct.values
})
dq_report
