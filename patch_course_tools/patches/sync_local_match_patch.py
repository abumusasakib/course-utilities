        # Check if note already exists by title to update rather than duplicate
        existing_notes = [n for n in client.list_notes() if n.get("title") == clean_title and n.get("folder_id") != "01m663bcat5w6pcagmdj5hgzz4"]
        if existing_notes:
            # Pick note already in target folder if present, otherwise latest note
            target_note = next((n for n in existing_notes if folder_id and n.get("folder_id") == folder_id), existing_notes[0])
            res = client.update_note(note_id=target_note["id"], content=content, title=clean_title, folder_id=folder_id)
            print(f"Updated existing note '{basename}' ({target_note['id']})")
            # Archive extra duplicates if found
            for dup in existing_notes:
                if dup["id"] != target_note["id"]:
                    try:
                        client.organize_note(dup["id"], dup.get("rev", 1), folder_id="01m663bcat5w6pcagmdj5hgzz4")
                        print(f"Moved duplicate note {dup['id']} to Trash")
                    except Exception as e:
                        print(f"Notice: could not move duplicate {dup['id']} to trash: {e}")
        else:
            res = client.create_note(title=clean_title, content=content, folder_id=folder_id)
            note_id = res.get("id") if isinstance(res, dict) else res
            print(f"Synced '{basename}' -> Inkstone note {note_id}")