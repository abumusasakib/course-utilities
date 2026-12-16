        # Check if note exists by title
        existing_notes = [n for n in client.list_notes() if n.get("title") == clean_title and n.get("folder_id") != "01m663bcat5w6pcagmdj5hgzz4"]
        if existing_notes:
            target_note = next((n for n in existing_notes if folder_id and n.get("folder_id") == folder_id), existing_notes[0])
            nid = target_note["id"]
            res = client.update_note(note_id=nid, content=content, title=clean_title, folder_id=folder_id)
            print(f"Updated existing Inkstone note {nid} ({clean_title})")
            for dup in existing_notes:
                if dup["id"] != nid:
                    try:
                        client.organize_note(dup["id"], dup.get("rev", 1), folder_id="01m663bcat5w6pcagmdj5hgzz4")
                        print(f"Moved duplicate note {dup['id']} to Trash")
                    except Exception as e:
                        print(f"Notice: could not move duplicate {dup['id']} to trash: {e}")
            return res
        else:
            res = client.create_note(title=clean_title, content=content, folder_id=folder_id)
            print(f"Created Inkstone note {res.get('id')} ({clean_title})")
            return res