"""Build the cleaned data and answer the 12 questions: python run.py"""
import duckdb, re
con = duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
for name, sql in re.findall(r'-- name: (\w+)\n(.*?;)', open('sql/02_answers.sql').read(), re.S):
    print(f'\n## {name}\n', con.execute(sql).df().to_string(index=False))
con.execute("COPY orders TO 'data/orders.parquet' (FORMAT parquet, COMPRESSION zstd)")
con.execute("COPY store_nights TO 'data/store_nights.parquet' (FORMAT parquet)")
