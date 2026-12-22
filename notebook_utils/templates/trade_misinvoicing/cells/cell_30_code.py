# Update metadata and generate final manifest
meta_path = out_dir / 'run_metadata.json'
try:
    with open(meta_path, 'r') as f:
        meta = json.load(f)
    meta.update({'manifest_generated_at': datetime.datetime.now(datetime.timezone.utc).isoformat()})
    with open(meta_path, 'w') as f:
        json.dump(meta, f, indent=2)
except Exception as e:
    print('Warning: unable to update run metadata with manifest_generated_at:', e)

exclude = {'manifest_of_outputs_recomputed.csv', 'manifest_of_outputs.csv', 'validation_report.csv', 'validation_report.json'}
manifest = []
for p in sorted([p for p in out_dir.glob('*') if p.name not in exclude]):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for chunk in iter(lambda: fh.read(8192), b''):
            h.update(chunk)
    manifest.append({
        'filename': p.name,
        'size_bytes': p.stat().st_size,
        'modified_utc': datetime.datetime.fromtimestamp(p.stat().st_mtime, datetime.timezone.utc).isoformat(),
        'sha256': h.hexdigest()
    })

tmp = out_dir / 'manifest_of_outputs.csv.tmp'
pd.DataFrame(manifest).to_csv(tmp, index=False)
os.replace(tmp, out_dir / 'manifest_of_outputs.csv')
print('Manifest generated and saved to outputs/manifest_of_outputs.csv')
