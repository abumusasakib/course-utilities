        # Check if note exists by title
        notes = client.list_notes(limit=100)
        existing = next((n for n in notes if n.get("title") == clean_title), None)
        if existing:
            nid = existing["id"]
            res = client.update_note(note_id=nid, content=content, title=clean_title, folder_id=folder_id)
            print(f"Updated existing Inkstone note {nid} ({clean_title})")
            return res
        else:
            res = client.create_note(title=clean_title, content=content, folder_id=folder_id)
            print(f"Created Inkstone note {res.get('id')} ({clean_title})")
            return res