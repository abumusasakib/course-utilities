        # Check if note already exists by title to update rather than duplicate
        existing_note = next((n for n in client.list_notes(limit=100) if n.get("title") == clean_title), None)
        if existing_note:
            res = client.update_note(note_id=existing_note["id"], content=content, title=clean_title, folder_id=folder_id)
            print(f"Updated existing note '{basename}' ({existing_note['id']})")
        else:
            res = client.create_note(title=clean_title, content=content, folder_id=folder_id)
            note_id = res.get("id") if isinstance(res, dict) else res
            print(f"Synced '{basename}' -> Inkstone note {note_id}")