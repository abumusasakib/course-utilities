    runner_py = f"""
import sqlite3, json, uuid, time, re

with open("{remote_json}", "r", encoding="utf-8") as f:
    items = json.load(f)

conn = sqlite3.connect("{remote_db}")
cur = conn.cursor()
for item in items:
    now = int(time.time())
    content = item['content']
    title = item['title']
    target_id = item.get('memo_id')
    tag_matches = re.findall(r'(?:^|\\s)#([a-zA-Z0-9_\\u4e00-\\u9fa5]+)', content)
    tags = list(dict.fromkeys(tag_matches))
    payload = json.dumps({{"tags": tags, "property": {{}}}}, ensure_ascii=False)

    if target_id is not None:
        cur.execute('''
            UPDATE memo SET content = ?, payload = ?, updated_ts = ? WHERE id = ?
        ''', (content, payload, now, target_id))
        print("Updated memo ID " + str(target_id) + " (" + title + ")")
    else:
        cur.execute("SELECT id FROM memo WHERE content LIKE ? AND row_status = 'NORMAL'", ('%# ' + title + '%',))
        row = cur.fetchone()
        if row:
            cur.execute('''
                UPDATE memo SET content = ?, payload = ?, updated_ts = ? WHERE id = ?
            ''', (content, payload, now, row[0]))
            print("Updated existing memo ID " + str(row[0]) + " (" + title + ")")
        else:
            uid = uuid.uuid4().hex[:16]
            cur.execute('''
                INSERT INTO memo (uid, creator_id, created_ts, updated_ts, row_status, content, visibility, pinned, payload)
                VALUES (?, 1, ?, ?, 'NORMAL', ?, 'PRIVATE', 0, ?)
            ''', (uid, now, now, content, payload))
            print("Inserted new memo (" + title + ", UID: " + uid + ")")
conn.commit()
conn.close()
"""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as pf:
        pf.write(runner_py)
        tmp_py = pf.name

    try:
        key_arg = f"-i {ssh_key}" if ssh_key else ""
        subprocess.check_call(f'scp {key_arg} "{tmp_json}" {ssh_user}@{ssh_host}:{remote_json}', shell=True)
        subprocess.check_call(f'scp {key_arg} "{tmp_py}" {ssh_user}@{ssh_host}:{remote_script}', shell=True)
        cmd = f'ssh {key_arg} {ssh_user}@{ssh_host} "python3 {remote_script} && rm -f {remote_json} {remote_script}"'
        subprocess.check_call(cmd, shell=True)
        print("Single memo SSH sync completed successfully.")
    finally:
        if os.path.exists(tmp_json):
            os.remove(tmp_json)
        if os.path.exists(tmp_py):
            os.remove(tmp_py)